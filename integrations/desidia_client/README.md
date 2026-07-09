# Copia de referencia — lado Desidia de la integración

Este folder **no es código que se ejecute desde aquí**. Es una copia de
respaldo/referencia de los archivos reales de **Control Desidia** (la
aplicación de escritorio PySide6 que usan los abogados) que se modificaron
para consumir esta API. La fuente de verdad y el código que realmente corre
siguen viviendo en `C:\RPA\Inventario\` en cada máquina, **fuera de este
repositorio y sin control de versiones propio** (solo con un backup manual
`.bak`).

Se agrega aquí por dos razones: (1) que cualquiera que revise este repo
pueda ver exactamente qué se tocó del lado consumidor sin tener acceso a
esa máquina, y (2) dejar un respaldo versionado de ese trabajo, aunque sea
manual.

**Importante — esto es una foto, no se actualiza sola.** Si `main2.py` o
`api_client.py` se vuelven a modificar en `C:\RPA\Inventario`, hay que
volver a copiarlos aquí a mano. Si el archivo de esta carpeta y el real
llegan a divergir, **el real siempre manda**. La solución de fondo (que no
dependa de acordarse de recopiar) sería convertir `C:\RPA\Inventario` en su
propio repositorio git — no se hizo todavía.

## Contexto: qué es esta integración

Este repositorio (`api_desidia_helena`) es una API intermedia que corre en
`http://127.0.0.1:8000` en la máquina de cada abogado. Reemplaza un scraping
web (Playwright) que Control Desidia usaba antes para traer datos del
portal jurídico **Helena** (SAP NetWeaver de la Alcaldía de Medellín), por
llamadas HTTP a dos servicios REST reales que expone Helena. Los dos
archivos de este folder son el lado de Control Desidia que llama a esa API.

## `api_client.py`

Cliente HTTP delgado hacia la API local. Vive en la raíz de la instalación
de Control Desidia (mismo folder que `main2.py`). Lee su configuración
(URL base, header de cliente, timeout) de una sección `[api]` en
`config.ini`, creándola con valores por defecto si no existe.

Diseño defensivo: cualquier fallo de red o de la API (no está corriendo,
timeout, error 5xx) se traduce en `None`/`False` en vez de lanzar una
excepción — quien lo llama decide si cae de vuelta a la consulta SQL contra
la base de datos legada de Desidia.

Métodos:

- **`login(usuario, password)`** — llama `POST /api/v1/auth/login`. La API
  valida esas credenciales contra Helena real antes de aceptar la sesión;
  si son inválidas, retorna un mensaje legible en vez de un código de error
  crudo.
- **`get_expediente(numero_proceso)`** — llama
  `GET /api/v1/expediente/{numero_proceso}`. Retorna `None` ante 404, error
  de red o timeout, para que el llamador use el fallback SQL.
- **`get_sabana()`** — llama `GET /api/v1/sabana`, el listado plano completo
  de todos los procesos ya sincronizados. Cada fila trae un campo
  `id_helena`: si no es `None`, ese proceso viene de una sincronización real
  contra Helena (su `estado` usa el vocabulario propio de Helena); si es
  `None`, el proceso solo existe por una migración de datos histórica
  anterior a esta integración, y su `estado` fue normalizado por ese script
  a un valor propio que no debe confundirse con el vocabulario real de
  Helena.
- **`sync_sabana(cedula_abogado)`** — **agregado en esta sesión de trabajo.**
  Llama `POST /api/v1/sabana/sync`, que dispara la sincronización real
  contra Helena para la cédula del abogado dado: la API llama a los
  servicios reales de Helena, recibe los procesos y documentos actuales de
  ese abogado, y los guarda en su propia base de datos. Retorna una tupla
  `(éxito, mensaje_de_error, resumen)`; el resumen trae cuántos procesos se
  recibieron, cuántos son nuevos y cuántos se actualizaron. Traduce los
  códigos de error que puede devolver la API (sesión no iniciada, sync ya
  en curso para esa cédula, credenciales de Helena inválidas, Helena caída
  o con timeout) a mensajes en español entendibles por el usuario final,
  en vez de mostrar un código técnico. Este es el método que reemplaza el
  disparo del scraping viejo — es la pieza que hace que el reemplazo del
  RPA por la API sea real desde la perspectiva del usuario de Desidia.

## `main2.py`

Aplicación principal de Control Desidia (PySide6). Es un archivo grande
(~6.500 líneas) que existía desde mucho antes de esta integración — **la
gran mayoría de su contenido no tiene relación con ella** (gestión de
expedientes, sentencias, actuaciones judiciales, etc.). Se incluye completo
(no solo un fragmento) para que quien lo revise tenga el contexto real
alrededor de cada cambio, pero las partes relevantes de la integración con
Helena son puntuales. Ubicación aproximada de cada una (el número de línea
puede correrse levemente si el archivo se sigue editando):

- **`DatabaseRepository.__init__`** (~línea 1393) — instancia un
  `ApiClient()` una sola vez por proceso de Desidia, reutilizado por todos
  los métodos de abajo.
- **`fetch_procesos_con_sentencias()`** (~línea 1538) — el listado
  principal de procesos que ve el usuario. Hace una fusión híbrida: para
  los procesos que ya tienen un `id_helena` asignado (pasaron por una
  sincronización real), usa los datos de la base de datos nueva; para el
  resto, usa la consulta SQL vieja contra la tabla legada `Helena`. Esto
  evita que procesos migrados desde el histórico (que quedaron con un
  estado genérico "Activo" que no corresponde al vocabulario real de
  Helena) se clasifiquen mal en los filtros de la interfaz (Activos /
  Finalizados).
- **`fetch_full_detail(num_proceso)`** (~línea 1822) — al abrir el detalle
  de un proceso, intenta primero `ApiClient.get_expediente(...)`; si falla
  por cualquier motivo, cae automáticamente a la consulta SQL legada, sin
  que el usuario note la diferencia salvo por la fuente del dato.
- **`get_current_user()`** (~línea 2383) — ya existía antes de esta
  integración (devuelve el `Id_Abogado` y nombre del abogado seleccionado
  como usuario activo en Desidia). No se modificó, pero es clave para el
  siguiente punto: se confirmó que `Abogados.Id_Abogado` en la base de
  datos de Desidia **es exactamente la cédula del abogado** (verificado
  contra varios abogados reales), no un identificador interno distinto.
- **`sync_helena_actual()`** (~línea 2394, **método nuevo**) — toma el
  `Id_Abogado` del usuario actualmente seleccionado en Desidia (que, como
  se explicó arriba, es su cédula), y llama
  `ApiClient.sync_sabana(cedula)`. Si no hay ningún usuario seleccionado,
  devuelve un mensaje de error claro en vez de fallar. Es el método que usa
  `lanzar_actualizador()` (ver más abajo).
- **`fetch_expediente_helena(num_proceso)`** (~línea 2562) — mismo patrón
  "API primero, SQL legado si falla" que `fetch_full_detail`.
- **`class DialogLoginHelena`** (~línea 2750) — ventana de login que se
  muestra obligatoriamente al abrir Desidia, antes de la ventana principal.
  Pide usuario y contraseña de red del abogado, los envía a
  `ApiClient.login(...)`, y solo deja continuar si la API confirma que son
  válidos contra Helena real. Las credenciales nunca se guardan en disco;
  la API las mantiene solo en memoria mientras el proceso esté corriendo.
- **`lanzar_actualizador()`** (~línea 6035, **reescrito**) — es el método
  detrás del botón que el usuario usa para traer datos actualizados de
  Helena. **Antes** de este cambio, este botón abría directamente el script
  de scraping web viejo (`Update_Helena_API.exe`), que navegaba el portal
  de Helena simulando un usuario para extraer los datos. **Ahora**, llama
  primero a `sync_helena_actual()` (arriba): si la sincronización real
  contra la API funciona, muestra al usuario un resumen (cuántos procesos
  se recibieron, cuántos son nuevos, cuántos se actualizaron, y cualquier
  advertencia). Solo si esa llamada falla (por ejemplo, la API no está
  corriendo en esa máquina), le pregunta explícitamente al usuario si
  quiere usar el scraping viejo como respaldo manual — nunca se activa
  automáticamente ni sin que el usuario lo apruebe.

### El cambio central de esta sesión de trabajo

`sync_helena_actual()` + la reescritura de `lanzar_actualizador()` son el
cambio que realmente hace que Desidia deje de depender del scraping web
para refrescar sus datos, y pase a usar la API REST real. Se probó en vivo,
de punta a punta, contra el ambiente de pruebas real de Helena: se
seleccionó un abogado real como usuario activo en Desidia, se hizo clic en
el botón de sincronizar, y la API recibió y guardó cientos de procesos
reales de ese abogado — confirmando que el flujo completo funciona desde
la perspectiva de alguien usando la aplicación, no solo en pruebas
automatizadas.

## Por qué esto no vive directamente en el repo de la API

Este repositorio (`api_desidia_helena`) es la API en sí — su propia
arquitectura en capas, sus propios tests, su propio ciclo de vida. Los
archivos de este folder pertenecen a un proyecto distinto (Control
Desidia), con su propia historia, dependencias (PySide6) y forma de
compilarse/distribuirse. Mezclar ambos códigos en el mismo repositorio
confundiría el límite entre "la API" y "quien la consume", que es
justamente el punto de tener una capa de integración separada: Desidia
consume esta API, no es parte de ella.
