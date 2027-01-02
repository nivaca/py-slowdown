# Registro de cambios

Los cambios notables de py-slowdown. Las versiones publicadas, con la
AppImage, el paquete de Debian, el RPM, el wheel y el código fuente, están en
[GitHub](https://github.com/nivaca/py-slowdown/releases).

## 2.4.4 — 2027-01-01

- La documentación, revisada en español y en inglés: redacción más llana, y
  comillas “ ” en español.
- El complemento de Firefox no cambió: su última versión es la de la 2.4.3.

## 2.4.3 — 2026-12-28

- Los textos en español citan con comillas inglesas (“ ”) en lugar de
  angulares (la interfaz en `locale/es.xml`, el mensaje en español de la
  extensión de Firefox, la página de manual, el instalador de Windows, los
  README, el registro de cambios y los comentarios).
- Un `.slx` cuya grabación no está donde dice ni a su lado ya no solo
  falla: el programa dice dónde estaba la grabación y ofrece Buscar la
  grabación…, que abre la elegida con los ajustes del `.slx`, y el `.slx`
  la nombra desde entonces. De un archivo que no es un `.slx` de
  py-slowdown, se dice que no lo es.
- Un `.slx` abierto con otro nombre que su grabación (`notas.slx` para
  `canción.mp3`) es el que se escribe cuando algo cambia, entonces y cuando
  se vuelva a abrir la grabación: ya no se hace a su lado una copia con el
  nombre de la grabación (`canción.slx`, `canción.mp3.slx`).
- El paquete se construye también con uv_build 0.14 (`uv_build>=0.10,<0.15`
  en `pyproject.toml`), el que trae ahora Fedora.

## 2.4.2 — 2026-12-17

- La AppImage, el `.run` y el `.deb` abren la ventana en sistemas sin las
  bibliotecas de X11 que Qt 6.5 y posteriores necesitan (un Ubuntu 22.04
  recién instalado no tiene `libxcb-cursor`, `libxcb-icccm`,
  `libxkbcommon-x11` y otras, y la AppImage terminaba con "no Qt platform
  plugin could be initialized"): las llevan, de Debian 10, en
  `opt/x11-libs/`, y `packaging/appimage/x11_libs.py`, al final del
  `sitecustomize.py` de su Python, carga cada una solo si el sistema no la
  tiene (`libxkbcommon` y su biblioteca x11, juntas); con sus avisos de
  copyright, y en `docs/TERCEROS_es.md`.

- El depósito de Zenodo lleva el código de la etiqueta en un `.zip`
  (`py-slowdown-VERSIÓN-source.zip`, hecho con `git archive`, con los
  manuales), con su firma, un `SHA256SUMS` firmado y la clave pública; antes
  era un `.tar.gz`. `tools/zenodo.py` sigue aceptando un depósito con
  `.tar.gz`, como los borradores de antes.
- El guion de publicación (`tools/release.py`) manda la extensión de
  Firefox a Mozilla y la adjunta solo cuando cambió su código: tiene su
  propia versión en `firefox/manifest.json`, que sube solo entonces, y las
  notas de una versión sin ella dicen en cuál está la última. Un cambio de
  la extensión sin versión nueva detiene la publicación antes de empezar.

## 2.4.1 — 2026-12-15

- Abrir de YouTube: cuando el sistema da la carpeta personal como la de
  música (como la escribe xdg-user-dirs si no había carpeta de música),
  las descargas van a `~/Music/py-slowdown`, no a `~/py-slowdown`.

## 2.4.0 — 2026-12-13

- Ecualizador > Ajustes guardados > Cambiar el nombre de un ajuste: uno de
  los ajustes propios con un nombre nuevo, con el viejo propuesto. Si ya
  hay otro ajuste propio con ese nombre, pregunta antes de reemplazarlo.
  Los ajustes del programa conservan sus nombres.
- El guion de publicación (`tools/release.py`) pone la etiqueta con la
  dirección de la clave de firma como la de quien etiqueta, para que GitHub
  la muestre como verificada.
- `tools/zenodo.py` y `tools/amo.py` solo mandan sus tokens al servidor de
  la API, por https: una dirección de otro servidor, en una respuesta o en
  una redirección, no recibe el token.

## 2.3.1 — 2026-12-09

- El guion de publicación (`tools/release.py`) pone la etiqueta con
  nicolasvaughan@proton.me, la dirección de la clave de firma, como la de
  quien etiqueta, para que GitHub la muestre como verificada; los commits
  conservan la suya.
- El instalador para Linux y macOS está ahora en Python: `install/install.sh`
  solo busca un Python 3.14 o posterior (o toma el de `--python`) y ejecuta
  con él `install/install.py`, que hace el entorno, el enlace, la entrada
  del menú y el tipo de los archivos `.slx`, o la aplicación de macOS, y
  los quita con `--uninstall`, como lo hacía el guion de shell.

## 2.3.0 — 2026-12-07

Los enlaces de YouTube desde Firefox.

- Una extensión de Firefox, “Abrir en py-slowdown” (`firefox/`), para el
  Firefox del computador: un clic derecho sobre el enlace de un video de
  YouTube (youtube.com, youtu.be, music.youtube.com), o sobre la página de
  un video (la canción que suena en YouTube Music), da *Abrir en
  py-slowdown*, y su botón abre el video que muestra la pestaña. En inglés,
  *Open in py-slowdown*. Sobre las canciones de YouTube Music, que tienen un
  menú propio, Mayús+clic derecho muestra el de Firefox. En Firefox para
  Android se instala, pero su botón solo dice que funciona en un computador
  con py-slowdown.
- El puente, el programa al que Firefox le da los enlaces (mensajería
  nativa), solo acepta el enlace de un video de YouTube y no le da a
  py-slowdown más que el video. El RPM y el .deb lo instalan para todos;
  `py-slowdown firefox-bridge install` lo instala para un usuario (con la
  AppImage, pip o el código fuente), `uninstall` lo quita, `status` dice
  dónde lo halla Firefox.
- `py-slowdown ENLACE` abre un video de YouTube desde la línea de
  comandos. Si ya hay una ventana abierta, el enlace va a ella (por un
  socket local) y no se abre otra; los archivos siguen abriéndose cada uno
  en su ventana.
- La versión publicada trae la extensión firmada por Mozilla
  (`py-slowdown-firefox-VERSIÓN.xpi`, sin listar en addons.mozilla.org).
- Los README nombran la carpeta de las descargas donde ahora se elige, en
  Configuración > YouTube….

## 2.2.0 — 2026-12-07

El audio de un video de YouTube, a partir de su enlace.

- Archivo > Abrir de YouTube (Ctrl+Shift+O): el enlace de un video de
  YouTube o de YouTube Music (tomado del portapapeles, si hay uno
  copiado); su audio se descarga con
  [yt-dlp](https://github.com/yt-dlp/yt-dlp) y se abre. Ctrl+V con un
  enlace copiado, o un enlace soltado desde el navegador sobre la ventana,
  hace lo mismo sin el diálogo. El enlace de una lista abre solo su video.
- El audio se guarda tal como lo manda YouTube (Opus o AAC), con el título
  y el identificador del video por nombre, en `~/Música/py-slowdown` o en
  otra carpeta; un video ya descargado se abre de allí enseguida.
- yt-dlp es un programa aparte, que no viene incluido: sin él, el programa
  dice cómo instalarlo. El RPM y el paquete de Debian lo recomiendan.
- Configuración > YouTube…: la carpeta de las descargas; la cuenta,
  ninguna o la de un navegador donde se entró a YouTube (Firefox o Google
  Chrome), cuyas cookies lee yt-dlp, sin pedir contraseña; y, con un
  navegador, la carpeta de sus cookies (donde el navegador las guarda, o
  un perfil o la carpeta de los perfiles, elegidos; una carpeta sin ellas
  no se acepta). Con Premium el audio llega hasta Opus a unos 300 kbps, y
  se abren los videos que piden una cuenta. El diálogo de Abrir de YouTube
  pide solo el enlace y dice en una línea dónde y cómo descarga, con un
  botón Configuración….
- yt-dlp recibe Node.js como entorno de JavaScript si no hay Deno, y la
  barra de estado dice qué audio llegó.

## 2.1.2 — 2026-12-01

- En español, “línea de comandos” en lugar de “línea de órdenes”, en la
  interfaz y en la documentación.
- Las versiones se publican solo en GitHub; el repositorio de Codeberg ya no
  se mantiene al día.

## 2.1.1 — 2026-11-29

- El botón de las velocidades tiene un velocímetro nuevo: un arco con cinco
  marcas, la aguja hacia lo rápido y su eje. Slowdown para Android tiene el
  mismo, en lugar de su botón Velocidades.

## 2.1.0 — 2026-11-29

Mandos más grandes, como en Slowdown para Android.

- Configuración > Tamaño de los mandos: las perillas, los íconos de los
  botones bajo la forma de onda y los textos de esos botones como eran
  (Normal), o 1,15 o 1,3 veces mayores (Grande, Más grande), para una
  pantalla grande vista desde el atril, o una pantalla táctil. Las cifras
  dentro de las perillas crecen con ellas.

## 2.0.0 — 2026-11-27

La altura de un pasaje, seguida nota a nota, con el detector de la altura
de [py-tuner](https://github.com/nivaca/py-tuner), un afinador del mismo
autor.

- Notas > Seguir la altura (P): la altura de la selección (o de la parte a
  la vista), seguida en segundo plano, dibujada como una curva sobre la
  forma de onda en una escala de notas (una línea en cada Do, o en cada
  semitono si hay sitio), con cada nota hallada nombrada y sus cents. Sigue
  la línea más fuerte; donde nada es claramente periódico, la curva deja un
  hueco. P otra vez la detiene; Notas > Borrar la curva de la altura la
  quita. La curva y sus notas se guardan en el .slx, y la afinación les
  cambia el nombre.
- Buscar la nota (K) mide de nuevo la nota que halla en sus armónicos, como
  py-tuner, a centésimas de cent (antes podía errar en más de un cent).
- El panel Notas muestra el espectro de la selección, con sus picos más
  claros nombrados y los armónicos de la nota hallada marcados.
- El detector es el `pitch.py` de py-tuner, copiado con sus pruebas: el
  período por el método de McLeod, la octava elegida por los armónicos, y
  cada armónico medido con exactitud para ajustar la fundamental con la
  inarmonicidad de una cuerda.

## 1.9.0 — 2026-11-26

Seleccionar arrastrando, la nota de un pasaje y un tono de referencia.

- Arrastrar sobre la forma de onda selecciona, como lo hacía (y lo sigue
  haciendo) Mayús+arrastrar. Un clic sin arrastrar lleva la posición allí,
  como antes; arrastrar ya no mueve la posición.
- Notas > Buscar la nota (K): la nota principal de la selección (o de los
  dos segundos desde la posición), con sus cents y su frecuencia, escrita
  sobre la selección y en un panel nuevo, Notas, con las otras notas que
  destacan. Se halla sumando, para cada fundamental posible entre Mi1 y
  Do7, lo que el espectro promediado tiene en sus armónicos.
- Notas > Tono de referencia (R): un tono que suena con la grabación o
  solo, en pausa o tocando, con su propio volumen. En el panel Notas: su
  nota y sus cents en perillas, un acorde sobre ella (la nota sola, con su
  quinta, con su octava, mayor, menor) y su sonido (puro, suave,
  brillante). [ y ] lo mueven un semitono; Tono en la nota encontrada lo
  pone en la nota recién hallada, como se oye con la altura cambiada.
  Notas > Afinación fija el La4 (de 415 a 446 Hz) para ambos.

## 1.8.0 — 2026-11-26

Un menú Archivo más corto.

- Archivo > Importar .xsc ya no está en el menú. Un archivo de Transcribe!
  (`.xsc`) se sigue abriendo con Archivo > Abrir, desde la línea de comandos
  o soltándolo en la ventana, como antes.
- `tools/release.py` publica ahora cada versión en Zenodo
  (`tools/zenodo.py upload --publish`), en vez de dejar un borrador;
  `--zenodo-draft` todavía lo deja. `tools/zenodo.py publish` publica un
  borrador que ya está allí (por omisión, el que espera con el título del
  proyecto).

## 1.7.0 — 2026-11-26

Desde dónde sigue Tocar/Pausa, y qué grabación abre un `.slx`.

- Al abrir un `.slx` cuya grabación está a la vez a su lado (por el nombre)
  y en la ruta que nombra, dos archivos distintos, el programa pregunta cuál
  abrir. Antes abría, sin preguntar, la de la ruta.
- Reproducción > Tocar desde la última pausa (una casilla, apagada al
  principio): Tocar/Pausa sigue entonces desde la última pausa (la línea de
  puntos), como Mayús+Espacio, en lugar de desde donde empezó a tocar (la
  línea entera). La pausa sigue llevando la posición a ese comienzo y
  marcando la pausa, así que se ven las dos líneas; movida a mano durante
  la pausa, toca desde allí. Vale para todos los archivos.
- El instalador para Windows se puede firmar con Authenticode por SignPath
  (firma de código gratuita para proyectos de código abierto, con el
  certificado de SignPath Foundation), desde
  `.github/workflows/installers.yml`, una vez que el proyecto sea aceptado
  allí; `CODE_SIGNING_POLICY.md` es su política, y el instalador dice ahora
  el nombre y la versión del producto.

## 1.6.1 — 2026-11-26

Un script para convertir de una vez muchos archivos de Transcribe!.

- `tools/xsc2slx.py` convierte a `.slx` todos los archivos de Transcribe!
  (`.xsc`) de una carpeta y de sus subcarpetas, con el py-slowdown
  instalado, de modo que cada grabación se abre como si se hubiera
  importado con Archivo > Importar .xsc. No es parte del programa: se pone
  en la carpeta de las grabaciones y se corre allí (`python3 xsc2slx.py`).
  No toca los `.xsc` y salta las grabaciones que ya tienen su `.slx` (salvo
  con `--force`); `--folder` los escribe en una sola carpeta, y `--dry-run`
  solo dice lo que haría.

## 1.6.0 — 2026-11-25

Se abren los archivos de Transcribe!, y el botón Marcar muestra el tempo
marcado.

- Se abren los **archivos de Transcribe!** (`.xsc`) (Archivo > Importar
  .xsc, Archivo > Abrir, la línea de comandos, o soltándolos en la ventana):
  su grabación llega con sus secciones y sus compases con nombre como
  marcadores, el primer pulso y el tempo de sus pulsos, sus bucles, su
  selección, su velocidad y su afinación, que desde entonces guarda su
  `.slx`.
- El botón **Marcar** muestra el tempo oído mientras se marca (“120 BPM”;
  “…” tras el primer golpe), y lo deja hasta que se abre otro archivo o se
  cierra este. Su ancho no cambia, así que la fila no se mueve.
- `tools/zenodo.py`: la descripción del depósito deja fuera la línea que
  lleva a los README en otras lenguas y la sección Screenshots, cuyas
  imágenes Zenodo no muestra.

## 1.5.0 — 2026-11-25

Seleccionar el archivo entero con Ctrl+A, y un depósito en Zenodo para cada
versión.

- **Seleccionar el archivo entero** (Reproducción, Ctrl+A): el archivo
  entero pasa a ser la selección.
- `tools/zenodo.py`: la descripción del depósito es ahora el README entero
  de la etiqueta, en HTML. El borrador recibe además el colaborador (el
  director del proyecto), los idiomas, el copyright, el repositorio en
  GitHub, el lenguaje de programación y el estado del desarrollo; estos
  últimos, por la API de registros de Zenodo, porque la de depósitos no los
  admite. El token puede guardarse en el llavero del escritorio
  (`secret-tool store --label="Zenodo token" service zenodo`) en vez de en
  `$ZENODO_TOKEN`; `tools/zenodo.py check-token` dice si hay uno.
- `tools/zenodo.py` prepara el depósito de una versión en Zenodo. `collect`
  deja en `dist/zenodo/` el árbol de la etiqueta como
  `py-slowdown-VERSIÓN-source.tar.gz`, con su firma, un `SHA256SUMS` del
  depósito, firmado, y la clave pública, y comprueba cada firma con solo esa
  clave (`--packages` añade los archivos de la versión). `upload` lo sube a
  Zenodo como borrador, versión nueva del depósito si ya lo hay, y nunca lo
  publica. `tools/release.py` reúne ahora el depósito después de la etiqueta
  y lo sube como borrador, salvo con `--no-zenodo`. Los metadatos están en
  `.zenodo.json`.

## 1.4.0 — 2026-11-25

Perillas para la velocidad y el volumen, un ecualizador de cinco bandas,
íconos propios del programa, y muchas cosas más pequeñas para practicar
mejor: deshacer los cambios del sonido, los bucles sobre la forma de onda,
un reloj de compases y pulsos, un modo compacto, una pantalla de inicio.

- **Acercar a la selección** (Ver, Z): solo la selección, con un poco de
  margen a cada lado; y en un panel táctil, pellizcar acerca o aleja
  alrededor de los dedos.
- **Una pantalla de inicio**: sin archivo, la forma de onda muestra las
  grabaciones abiertas últimamente, cada una con un pequeño dibujo de su
  forma de onda (de sus picos guardados); un clic abre una; una que ya no
  está se ve en gris, no encontrada. El reloj vuelve a cero al cerrar un
  archivo.
- **Modo compacto** (Ver, Ctrl+Mayús+M): solo los mandos y una forma de
  onda baja, sin los paneles del costado ni la barra de estado, en una
  ventana pequeña encima de las demás, para practicar junto a una
  partitura; al quitarlo, la ventana como estaba.
- **Un panel Sonido**, al costado de la ventana, debajo de Marcadores y
  bucles: los canales y el filtro (como el menú Oír, los dos siempre de
  acuerdo) y el ecualizador, que ya no es una ventana aparte. EQ y Oír >
  Ecualizador lo muestran; Ver > Sonido lo muestra o lo esconde.
- **Un reloj que cambia**: un clic en el tiempo muestra el que falta, y,
  con un primer pulso, el compás y el pulso (al tempo de la cuenta previa,
  tantos pulsos por compás como golpes tiene); se recuerda.
- **El archivo entero encima de una vista de cerca**: con la vista
  acercada, una franja encima de la forma de onda muestra el archivo
  entero, la parte a la vista sombreada y la posición en rojo; un clic o un
  arrastre allí muestra esa parte.
- **La curva y los ajustes guardados del ecualizador**: una curva encima
  de las perillas muestra lo que hace de 20 Hz a 20 kHz; Ajustes guardados
  tiene algunos para la música (Más graves, Oír la línea del bajo, La voz y
  los solos adelante, Brillante, Cálido, Sin el siseo) y los del usuario,
  guardados con un nombre y quitados de nuevo.
- **Perillas que muestran que se giran, también desde el teclado**: el
  puntero sobre una perilla es una mano y enciende su borde; Tab llega a
  las perillas, cuyo borde también se enciende, y las flechas la mueven un
  paso, RePág y AvPág más, Inicio la devuelve a su valor de siempre.
- **Un menú en cada perilla**: un clic derecho en una perilla ofrece sus
  valores de costumbre (las velocidades elegidas; los intervalos de 1, 2,
  3, 5, 7 y 12 semitonos; pasos de cents, de volumen y de decibeles), con
  el de ahora marcado, y Volver a su valor de siempre.
- **La perilla de la velocidad se detiene en las velocidades elegidas**:
  arrastrada, se queda en una velocidad de la lista (50 %, 75 %, 100 %…)
  cuando pasa a unos pocos grados de ella; la rueda y las teclas la mueven
  como antes.
- **Los bucles sobre la forma de onda**: cada bucle guardado es una banda
  de su color al pie de la forma de onda, con su nombre; un clic en ella lo
  elige, lo repite y va a su comienzo.
- **El valor recién cambiado, grande sobre la forma de onda**: una
  velocidad cambiada desde el teclado o desde el menú de las velocidades, o
  una altura cambiada desde el teclado, se ve en el medio de la forma de
  onda por un momento, y luego se desvanece.
- **Deshacer los cambios del sonido** (Reproducción, Ctrl+Mayús+N): a la
  vez, velocidad 100 %, la altura de la grabación, sin los formantes, los
  dos canales sin filtro y el ecualizador plano; el volumen se queda.
- **Íconos propios en todos los botones**: Marcador, Velocidades y EQ, que
  tenían texto (una cinta con un +, un velocímetro y tres deslizadores), y
  los botones de la reproducción, el de repetir y el parlante del volumen,
  que tenían los de Qt, de otro estilo y no siempre aptos para un tema
  oscuro. Todos dibujados en los colores del tema (claro u oscuro, en
  cualquier sistema), blancos sobre un botón encendido. Los botones de la
  reproducción son una quinta parte más grandes.
- **Un ecualizador de cinco bandas**: el botón EQ, a la derecha de los
  mandos, u Oír > Ecualizador, abre cinco perillas (60 Hz, 250 Hz, 1 kHz,
  4 kHz y 12 kHz, cada una de −12 a +12 dB), con Encendido, para comparar,
  y Plano. El sonido cambia a medida que se giran, sin chasquidos; EQ se
  ve lleno mientras cambia el sonido. Se guarda con cada archivo (también
  en su `.slx`); se aplica a una exportación como se oye, sin sus 40 ms de
  retraso.
- **Repetir sin selección repite el archivo entero**: L, o el botón de las
  dos flechas, sin nada seleccionado, sigue desde el principio al llegar al
  final del archivo (una vez leído hasta el final). Se guarda con el
  archivo.
- **La velocidad es una perilla**, como la altura: su valor dentro, en por
  ciento, 100 % arriba, de 25 a 100 % en su mitad izquierda y de 100 a
  300 % en la derecha; 5 % por cada muesca de la rueda, un doble clic la
  devuelve a 100 %. La barra y la casilla de al lado se van; 1× y
  Velocidades se quedan.
- **El volumen también es una perilla**, junto a la altura, de 0 a 100 % (el
  sonido de la grabación), con **Refuerzo**, que multiplica el sonido por
  1,8 y deja el número de la perilla como está (Configuración > Refuerzo del
  volumen: ×1,2, 1,5, 1,8, 2, 2,5 o 3); donde eso es más fuerte que la
  grabación (desde 75 % con ×1,8), el valor y el indicador de la perilla se
  ven en rojo. Una grabación guardada por la 1.3 por encima de 100 % se abre
  reforzada, a más o menos el mismo volumen.
- **La flecha de Guardar**, en la pregunta antes de cerrar un archivo:
  Guardar siempre, en esta grabación (desde entonces se guarda al hacerlo,
  sin preguntar); Guardar siempre, en todas las grabaciones (se apaga
  Preguntar si guardar); No guardar nunca los cambios de esta grabación (el
  título lo dice). Configuración > Cambios de esta grabación muestra la
  elección de la grabación, y la deshace.
- El panel de los mandos está centrado bajo la forma de onda, sus dos filas.
- El manual en español remitía a la sección de la cuenta previa con un “??”.

## 1.3.1 — 2026-11-24

- **Las marcas de las perillas de la altura se ven en los temas oscuros.**
  Se dibujaban con el color “Mid” del tema, que en muchos temas oscuros
  (NordicDarker de KDE, por ejemplo) es el del fondo; ahora se dibujan con
  el color del texto, algo transparente, como el borde de las perillas.

## 1.3.0 — 2026-11-24

Hecha para practicar: una pausa vuelve adonde empezó a tocar, la cuenta
previa entra en los pulsos de un primer pulso que no se pierde, la altura
se fija en semitonos y cents con dos perillas, y los ajustes de cada
grabación viajan en un archivo `.slx` propio, que se guarda cuando se pide.

- **Una pausa vuelve adonde empezó a tocar**: Espacio, o el botón, pausa y
  lleva la posición de vuelta allí, para tocar otra vez el mismo pasaje
  desde el mismo lugar; la barra de estado dice dónde se pausó. Si se mueve
  mientras suena, vuelve al lugar nuevo; con una selección que se repite,
  dentro de ella; al final del archivo, también. Reproducción > Seguir
  desde la pausa (Mayús+Espacio) sigue desde donde se pausó, como hacía
  Espacio hasta ahora. Mientras no suena, el lugar de esa pausa se marca
  en la forma de onda con una línea roja de puntos y un signo de pausa al
  pie.
- **El volumen sube hasta 150 %**, para grabaciones hechas bajas; su valor
  aparece en por ciento junto a la barra, y por encima de 100 % la barra y
  el número están en rojo. Lo que pasa del máximo se recorta.
- **La altura en semitonos y cents**, cada uno con una perilla (el 0
  arriba), su valor escrito en el centro y una raya corta en el borde: un
  paso por cada muesca de la rueda del ratón, y un doble clic la vuelve a 0.
  Los semitonos de −12 a +12, los cents (centésimas de semitono) de −50 a
  +50, para afinar una grabación con un instrumento; se suman. Ctrl+↑ y
  Ctrl+↓ mueven un semitono y conservan los cents; mover los cents nunca
  hace saltar los semitonos. El volumen pasa a la derecha de la primera
  fila, para dejar sitio.
- **Ir al principio va al primer pulso** (Inicio, el botón, el menú)
  cuando la cuenta previa está encendida y el archivo tiene un primer
  pulso, para que la cuenta lleve a él; si no, al principio del archivo.
  Su descripción emergente dice a cuál.
- **Cada archivo empieza con lo de siempre**: un archivo sin nada guardado
  se abre a velocidad normal, con la altura de la grabación, los dos
  canales, los formantes apagados y la cuenta previa a 100 pulsos por
  minuto, no con lo del archivo anterior (también si se suelta en la
  ventana); uno con ajustes guardados recibe los suyos; la cuenta previa
  queda apagada y el volumen en 100 % (el volumen se guarda ahora con cada
  archivo). Los golpes de la cuenta se quedan.
- **Sin el botón Formantes**: conservar los formantes queda solo en el
  menú, Reproducción > Conservar los formantes (en gris, como lo estaba el
  botón, mientras la altura es la de la grabación). Las dos perillas de la
  altura y el botón ø (la altura original, antes 0) quedan a la misma
  distancia.
- **Cuenta previa > Golpes**: cuántos golpes da la cuenta previa (4 al
  principio), de una lista en el menú (de 1 a 8, 12, 16), el elegido
  marcado; el diálogo sigue aceptando cualquier número de 1 a 16.
- **Preguntar si guardar antes de cerrar un archivo** (Configuración,
  marcado al principio): lo que se hace en un archivo (marcadores, bucles,
  cómo se toca) se guarda solo con Archivo > Guardar el .slx (Ctrl+S) o al
  cerrarlo, abrir otro o salir, cuando el programa pregunta: Guardar,
  Descartar (la posición se guarda) o Cancelar. El título empieza con •
  mientras hay cambios. Sin marcar, todo se guarda a medida que se hace:
  cada marcador o bucle que se añade, renombra o quita se escribe en
  `bookmarks.json` y en el `.slx` en ese momento.
- **Ctrl+W cierra el archivo y deja abierto el programa; Alt+F4 (o Ctrl+Q)
  lo cierra**, igual en todos los escritorios (no las teclas estándar de
  Qt, que cambiaban con él).
- **Archivo > Guardar el .slx** (Ctrl+S) escribe el `.slx` de la grabación
  enseguida, sin cerrarla; con Archivos de ajustes en No se guardan, lo
  escribe igual junto a la grabación.
- **Los archivos de ajustes terminan en `.slx`**: `canción.slx` para
  `canción.mp3` (y `canción.flac.slx`, si `canción.slx` es de otro
  archivo), con XML dentro, como antes. Los `canción.xml` de 1.2.0 se leen
  todavía, y se borran cuando está escrito su `.slx`. Abrir un `.slx`
  (Archivo > Abrir, el administrador de archivos, o soltándolo en la
  ventana) abre su grabación, donde dice o, si se movió con él, a su lado.
  Los instaladores hacen de py-slowdown el programa de los `.slx`: en Linux,
  un tipo propio, `application/x-py-slowdown`, en el RPM, el paquete de
  Debian, el instalador de la AppImage e `install/install.sh`; en Windows,
  en el registro, como programa de los `.slx` solo si no había otro (los
  modelos de Simulink también terminan en `.slx`); en macOS, un tipo que la
  aplicación declara.
- **El primer pulso, un marcador propio**: Cuenta previa > El primer pulso
  está aquí (Mayús+C), o el clic derecho sobre la forma de onda, marca el
  primer pulso de la grabación con un marcador verde con un 1, en negrita
  en el panel, guardado con los demás marcadores (en `bookmarks.json` y en
  el `.slx`); así no se pierde cuando la posición se mueve o el archivo se
  cierra. Hay uno por archivo; Cuenta previa > Quitar el primer pulso lo
  quita. Con él, la grabación entra tras la cuenta en el pulso más cercano
  de la rejilla que forman el primer pulso y el tempo, empiece donde
  empiece; el desfase de la cuenta previa sobra entonces, y su diálogo lo
  muestra en gris. Si hay un primer pulso, el tempo de la cuenta se guarda
  con el archivo aunque esté apagada. Cuenta previa: el primer pulso en la
  posición sale del clic derecho (lo hace la entrada del menú).

## 1.2.0 — 2026-11-24

Los ajustes de cada grabación viajan con ella, en un archivo XML de su
nombre; velocidades propias en un botón; una calidad de reproducción a
elegir; y una ventana más clara: Oír y Cuenta previa en la barra de menús,
botones que muestran cuándo están encendidos.

- **Formantes solo con la altura movida**: el botón Formantes (y
  Reproducción > Conservar los formantes) está apagado mientras la altura
  es la de la grabación, donde no cambia nada; guarda su estado.
- **Los botones encendidos se ven encendidos**: Formantes y el botón de
  repetir, encendidos, se ven llenos del color de selección del tema (de
  gris, si están encendidos pero apagados), y no apenas hundidos.
- **Velocidades elegidas de antemano**: el botón Velocidades, junto a 1×, y
  Reproducción > Velocidades elegidas muestran velocidades en por ciento
  (al principio 50, 60, 70, 75, 80, 90, 100, 110, 125 y 150), con la que
  suena marcada; Cambiar las velocidades cambia la lista, Restaurar las de
  siempre la devuelve. El deslizador se queda.
- En cada menú, ya no hay dos acciones con la misma letra de Alt, en
  ninguno de los dos idiomas (Ir al final y Conservar los formantes la
  tenían; una prueba las revisa todas).
- **Los ajustes de cada grabación en un archivo XML de su nombre**: al
  cerrar un archivo, su posición, velocidad, altura, formantes, manera de
  oír, selección, cuenta previa, marcadores y bucles se escriben en
  `canción.xml` (para `canción.mp3`), con la ruta completa, el tamaño y la
  fecha de la grabación. Viaja con la grabación: si se mueven o se copian
  juntos, todo vuelve; al abrir un archivo, manda su XML. Si `canción.xml`
  es de otro archivo, es `canción.flac.xml`. Configuración > Archivos de
  ajustes de cada grabación: junto al archivo de audio (al principio), en
  una carpeta, o no se guardan.
- **Sin los botones Cuenta previa y Oír**: bastan sus menús; el botón
  Marcar se queda. Lo que hace ahora la cuenta previa lo dice la barra de
  estado, con el puntero sobre las acciones de su menú.
- **Oír y Cuenta previa tienen sus propios menús**, en la barra de menús,
  entre Reproducción y Marcadores: Oír tiene los canales y los filtros
  (como su botón), y Cuenta previa tiene Contar antes de tocar, Marcar el
  tempo y los ajustes de la cuenta previa, que ya no están en Reproducción
  ni en Configuración.
- **Calidad de la reproducción** (Configuración): la más alta, el motor R3
  de Rubber Band como hasta ahora; más liviana, R3 con una ventana corta,
  que necesita la mitad del procesador y tiene menos retraso, con algo
  menos de detalle en los graves; o el motor anterior, R2, de ataques
  nítidos, que algunos prefieren para la batería y la percusión. Cambia
  mientras suena, y se recuerda. Las exportaciones usan siempre la más
  alta.

## 1.1.0 — 2026-11-24

Para trabajar con la música: exportar lo que se oye, oír una parte de la
mezcla, guardar bucles y cada archivo como se tocó, cambiar las teclas; y
los archivos se leen mucho más rápido.

- **Toda la forma de onda enseguida, la segunda vez**: una vez leído un
  archivo, su forma de onda se guarda en la carpeta de caché (unos 4 MB por
  hora y media, de los 200 archivos abiertos más recientemente), y la vez
  siguiente toda la forma de onda y la duración exacta están apenas se
  abre, mientras el sonido se lee como antes. Un archivo que cambió se lee
  de nuevo.
- **Atajos de teclado propios**: Configuración > Atajos de teclado muestra
  cada acción con sus teclas; un clic en las teclas y las nuevas las
  cambian (un pedal de pie que manda teclas sirve igual). Unas teclas en
  dos acciones no se aceptan, Restaurar los de siempre los devuelve, y solo
  se guardan los cambiados. Ayuda > Atajos de teclado muestra las teclas
  como están. Las páginas de manual dicen Mayús+L y Ctrl+E.
- **Cada archivo como se tocó**: al cerrar un archivo, su velocidad, su
  altura, los formantes, la manera de oír, la selección (y si se repetía)
  y, con la cuenta previa encendida, el tempo y el desfase de la cuenta se
  guardan con sus marcadores, y vuelven al abrirlo de nuevo. Solo se guarda
  lo que no es lo de siempre; un archivo sin nada guardado los deja como
  están.
- **Bucles, selecciones guardadas con un nombre**: Reproducción > Guardar la
  selección como bucle (Mayús+L), o Guardar la selección en la pestaña
  nueva Bucles del panel (ahora Marcadores y bucles), guarda la selección,
  y su nombre se escribe en la lista. Un doble clic en sus tiempos la vuelve
  a elegir, la repite y va a su comienzo. Se guardan para cada archivo, con
  sus marcadores.
- **Exportar el audio**: Archivo > Exportar el audio (Ctrl+E) guarda el
  archivo entero, o la selección, como suena: a la velocidad y la altura
  elegidas, con los formantes si se conservan y, si se pide, como se oye
  (Oír). En WAV, FLAC, MP3 u Opus, con el nombre de la grabación, su
  velocidad y su altura. Se hace en segundo plano, con una barra de
  progreso y Cancelar, mientras la grabación sigue sonando (unas 13 veces
  más rápido que el tiempo real). El archivo entero a 1× es el archivo
  mismo, muestra por muestra; una selección entra y sale en una rampa
  corta; un filtro no lo atrasa.
- **Oír una parte de la mezcla**: Reproducción > Oír, y el botón Oír de la
  segunda fila, eligen los canales (los dos, solo el izquierdo o el
  derecho, los dos en uno, o la mezcla sin su centro, donde suelen estar la
  voz y el solo) y un filtro (solo los graves, debajo de 250 Hz, para
  seguir la línea del bajo, o todo menos los graves). Los filtros son de
  fase lineal y se aplican bloque tras bloque sin costuras; un cambio,
  mientras suena, pasa de uno a otro en un fundido. La elección se
  recuerda.
- **Conservar los formantes**: el botón Formantes, junto a la altura, y
  Reproducción > Conservar los formantes hacen que Rubber Band conserve los
  formantes cuando la altura se mueve, de modo que una voz o un instrumento
  conserva su timbre natural en vez de sonar más pequeño (más agudo) o más
  grande (más grave). Se cambia mientras suena, y se recuerda.
- **La forma de onda llena la ventana al abrir un archivo**: se dibujaba
  mientras el archivo todavía se leía, y a veces se quedaba así, a medias o
  a la escala de la duración que el archivo anunciaba, hasta que otra cosa
  (un clic, cambiar el tamaño de la ventana) la volviera a dibujar. Ahora
  se redibuja a medida que el archivo se lee, y con su duración real cuando
  termina de leerse.
- **Una forma de onda más liviana**: mientras se lee un archivo se
  redibuja a lo sumo cinco veces por segundo; mover la posición ya no
  rehace sus imágenes durante la lectura, y Qt las hace de un solo mapa de
  bytes, más del doble de rápido (2,7 ms en vez de 12 en una pantalla de
  3800 píxeles).
- **La mitad del espacio para las muestras decodificadas**: se guardan en 16
  bits, no en coma flotante de 32 (1,3 GB para dos horas en estéreo, no
  2,5 GB). Un archivo de 16 bits se guarda muestra por muestra; lo que pase
  del máximo se recorta.
- **Los archivos se abren más rápido**: FFmpeg da ya las muestras en 16
  bits, se guardan en bloques y no en trozos de mil cuadros, y PyAV
  decodifica en varios hilos donde el códec lo permite. Un archivo de 30
  minutos se lee en 1,3 s y no en 2,2 si es MP3, y en 0,3 s y no en 1,2 si
  es FLAC.
- **Los archivos largos se leen en cuatro partes a la vez**: un archivo de
  cuatro minutos o más en MP3, FLAC, Ogg Vorbis u Opus se lee por partes,
  cada una en un proceso propio, y cada parte se une a la anterior solo
  donde un segundo de ambas coincide muestra por muestra; si no, el archivo
  se lee de corrido. El resultado es siempre el de una lectura seguida. Un MP3
  de 98 minutos se lee en 3,1 s y no en 7,5. El AAC, y un
  archivo tocado a otra frecuencia que la suya, se leen de corrido.

## 1.0.0 — 2026-11-24

La primera versión estable.

- **La altura, en semitonos**: de 12 abajo a 12 arriba, de uno en uno o en
  décimas (para afinar con un instrumento una grabación desafinada), sin
  cambiar la velocidad, y mientras suena, sin chasquidos (la opción de
  Rubber Band para la altura que cambia mientras suena). La casilla Altura,
  junto a la velocidad; Ctrl+↑ y Ctrl+↓; Mayús+N, o el botón 0, para la
  altura original. Medido, un tono queda a menos de un centésimo de
  semitono de la altura pedida.
- **La cuenta previa se oye en los auriculares Bluetooth**: muchos se
  silencian mientras reciben silencio y despiertan tarde para un golpe
  corto, así que se tragaban la cuenta. Ahora empieza con un soplo muy
  tenue, 0,4 s antes del primer golpe, y lo mantiene entre los golpes; los
  golpes son más llenos (60 ms, una nota y su octava). El pulso aparece en
  la forma de onda con el primer golpe.
- **El desfase de la grabación después de la cuenta previa**: cuando el
  primer pulso de la grabación no está justo en la posición, Desfase de la
  grabación, en el diálogo de la cuenta previa, la hace entrar antes
  (negativo) o después (positivo), hasta 2 segundos de la grabación, para
  que entre en el pulso a cualquier velocidad; antes, solo hasta el último
  golpe, que no se corta.
- **Reabrir el último archivo al empezar** (Configuración): el programa
  vuelve a abrir el último archivo, donde se dejó, salvo que se nombre otro
  en la línea de comandos. Al principio, desactivado.
- **El primer pulso sobre la forma de onda**: un clic derecho sobre el
  primer pulso de la grabación, Cuenta previa: el primer pulso está aquí,
  fija el desfase de la posición a él (y activa la cuenta previa); una línea
  verde con un 1 muestra dónde lo espera la cuenta.
- **Marcar el tempo**: el botón Marcar, junto a Cuenta previa, o la tecla T,
  pulsados con el pulso mientras suena la música, miden su tempo (el valor
  del medio de los intervalos entre los ocho últimos golpes; una pausa de
  más de dos segundos empieza otra vez), que pasa a ser el de la cuenta
  previa; a otra velocidad, con la cuenta siguiéndola, se guarda el tempo
  de la grabación. El diálogo de la cuenta previa también tiene un botón
  Marcar.
- **Los ajustes de la cuenta previa se encuentran fácil**: una flecha junto
  al botón Cuenta previa los abre, y también Configuración > Cuenta previa
  (además de Reproducción > Ajustes de la cuenta previa); la etiqueta del
  botón dice cuáles son.
- Los mandos están en dos filas, la velocidad, la altura y el volumen debajo
  de los demás: en una sola, la ventana no cabía en una pantalla de 1366
  píxeles.

## 0.2.0 — 2026-11-24

- **Instaladores para Windows y macOS**, que llevan su propio Python, Qt,
  FFmpeg y Rubber Band: para Windows 10 y posteriores, un instalador hecho
  con Inno Setup, solo para el usuario (sin permisos de administrador) o
  para todos, con su entrada en el menú Inicio y py-slowdown en “Abrir con”
  para los archivos de audio; para macOS 13 y posteriores, una imagen de
  disco con py-slowdown.app, para Apple Silicon y para Intel. GitHub los
  hace, los prueba y los quita, en sus propias máquinas, y se firman como
  los demás archivos.
- **Un instalador para cualquier Linux** (`.run`), hecho de la AppImage:
  para el usuario o, con sudo, para todos, con la orden, la entrada del
  menú, los íconos, las páginas de manual y un desinstalador.
- **El sonido ya no se corta mientras suena** (en la 0.1.0, más o menos una
  vez por segundo en un archivo largo): cada vez que la posición avanzaba un
  píxel, la forma de onda se dibujaba otra vez, lo que tardaba más de 100 ms
  e impedía que el sonido llegara a la tarjeta. Ahora se dibuja una vez, y
  al moverse la posición solo se copia; la tarjeta tiene además un búfer
  mayor (0,1 s).
- **Repetir una selección, sin pausa**: Mayús+arrastrar sobre la forma de
  onda, I y O en la posición, o “Seleccionar de aquí al marcador
  siguiente”; luego Reproducción > Repetir la selección (L), o su botón. El
  final de la selección se funde en una centésima de segundo con lo que
  precede a su principio, antes del estiramiento, de modo que el pasaje
  suena como un solo flujo a cualquier velocidad.
- **Cuenta previa antes de tocar** (Reproducción > Contar antes de tocar,
  C, o su botón): de 1 a 16 golpes a 20–300 BPM, el primero más agudo, y
  luego la grabación; el tempo puede seguir la velocidad (120 BPM a 0,5× se
  cuentan a 60); la forma de onda muestra el pulso en grande.
- **Los archivos que se abren desde el Finder** (Abrir con, o soltados sobre
  el ícono del Dock) los abre la ventana.
- **Los marcadores y el sonido decodificado, en las carpetas de cada
  sistema**: `%APPDATA%` y `%LOCALAPPDATA%` en Windows, `~/Library` en macOS
  (en Linux, como antes).
- Los manuales y los README explican cómo instalarlo en cada sistema, y qué
  hacer cuando Windows o macOS avisan que el programa no está firmado por
  ellos.

## 0.1.0 — 2026-11-24

La primera versión.

- **Abre archivos de audio y el sonido de los videos**: MP3, M4A/AAC, MP4,
  FLAC, WAV, AIFF, Ogg, Opus, WMA y lo demás que lea FFmpeg, mediante
  PyAV, o con el programa ffmpeg donde PyAV no está (como en Fedora). Se
  leen en segundo plano a un archivo temporal mapeado en memoria, de modo
  que una grabación larga se puede tocar mientras todavía se lee.
- **Una forma de onda** con una regla de tiempos, lo ya tocado en otro
  color, los marcadores, acercar y alejar alrededor del puntero
  (Ctrl+rueda) y una barra de desplazamiento; un clic o un arrastre mueven
  la posición.
- **Los mandos de siempre**: tocar, pausar, detener, al principio, al
  final, atrás y adelante una longitud de salto (de 1 a 60 s; con el botón
  apretado siguen), un segundo atrás o adelante, y el volumen.
- **La velocidad de 0,25× a 3×**, que se cambia mientras suena, sin cambiar
  la altura, con el motor R3 de la biblioteca Rubber Band; a 1× el archivo
  suena tal cual, muestra por muestra.
- **Marcadores** con nombre, sobre la forma de onda y en un panel lateral;
  anterior y siguiente; se exportan como texto. Se guardan por archivo,
  con el punto donde se dejó, y sigue desde allí.
- **Una interfaz en inglés y en español**, también las palabras propias de
  Qt.
- **Paquetes**: un RPM firmado (también en Copr), una AppImage y un paquete
  de Debian que llevan su propio Rubber Band y su propio PortAudio, el
  wheel, el código y un ZIP, todos los archivos firmados, con SHA256SUMS;
  un instalador para Linux y macOS; páginas de manual y manuales de
  usuario (PDF) en inglés y en español.
