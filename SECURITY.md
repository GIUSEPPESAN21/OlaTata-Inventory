# Protocolo de seguridad de SAVA Software

Programa de inventario y ventas de **Ola Tata**, hecho y mantenido por SAVA Software. Aplica el protocolo de seguridad
de SAVA (vigente desde el 18 de diciembre de 2026) a **todo** cambio en este repositorio. Un cambio que no pase esta
lista no se une a `main`. El detalle de cada control está en `docs/SEGURIDAD.md`.

## Reportar un problema de seguridad

Si encuentras una falla, no abras un issue público. Escríbenos por WhatsApp a SAVA Software
(https://wa.me/573222074527) con el detalle. Respondemos en el horario de soporte.

## Lista obligatoria antes de unir a `main`

### 1. Secretos
- [ ] Ningún token, clave, PIN, contraseña ni llave aparece en el código, en las pruebas, en los commits ni en los
  mensajes de error. Solo viven en `st.secrets` (Streamlit Cloud) y en `.streamlit/secrets.toml` local, que está en
  `.gitignore`.
- [ ] Los ejemplos usan valores falsos evidentes (`"..."`, `"cambia-esto"`).
- [ ] El token de GitHub es *fine-grained*, limitado a los repositorios de datos de la app, con permiso solo de
  *Contents* (lectura y escritura) y con fecha de vencimiento.
- [ ] Si un secreto se expone, aunque sea un minuto: se revoca y se crea uno nuevo **ese mismo día**.

### 2. Acceso y sesiones
- [ ] Cada acción revisa el rol en la lógica (`core.permissions.requerir()`), no solo ocultando botones o menús.
- [ ] Claves guardadas solo como hash lento (bcrypt). Nunca texto plano en la base.
- [ ] Comparaciones de claves, PIN y firmas en tiempo constante (`hmac.compare_digest`).
- [ ] Límite de intentos fallidos en el servidor, no solo en la sesión del navegador.
- [ ] La sesión vence sola y el botón «Cerrar sesión» la borra.

### 3. Entradas y salidas
- [ ] Todo texto libre pasa por `core.excel_safe.excel_safe()` antes de guardarse.
- [ ] Todo valor dinámico dentro de HTML (`unsafe_allow_html`, `st.html`, páginas estáticas) pasa por `html.escape`.
- [ ] Archivos subidos: solo el tipo esperado, tamaño razonable, error amable si no se pueden leer.
- [ ] Toda llamada de red lleva `timeout`.
- [ ] Los errores que ve el usuario no muestran rutas, tokens ni trazas (`showErrorDetails = "none"`).

### 4. Datos personales (Ley 1581 de 2012)
- [ ] Solo se piden los datos necesarios, con autorización registrada.
- [ ] Teléfonos, correos y nombres de clientes solo los ven los roles que los necesitan.
- [ ] Ningún dato real de clientes en el repositorio de código: los datos viven en el repositorio privado de datos.

### 5. Dependencias, revisión y pruebas
- [ ] Versiones acotadas en `requirements.txt` y `pip-audit` sin vulnerabilidades conocidas (lo corre el CI).
- [ ] Todo cambio llega por rama, con `ruff check .` y `pytest` en verde.
- [ ] Cambios en acceso, pagos, datos personales o secretos llevan una prueba nueva que lo cubra.
- [ ] Después de unir a `main`, se reinicia la app en Streamlit Cloud (*Reboot app*) y se verifica que abra.

## Sesión de 12 horas en una cookie firmada (dic-2026)

- Al entrar, el navegador guarda la cookie `olatata_sesion` con una **ficha firmada** (HMAC-SHA256,
  `core/sesion.py`). La ficha **no lleva la clave ni su hash**: lleva el id del usuario, el perfil, el `session_epoch`,
  una huella corta del hash de la clave, la hora de entrada y un número al azar. Se compara en tiempo constante y se
  rechaza si mide más de 1024 caracteres o tiene otra forma.
- La llave de firma se deriva de los secrets del servidor (`SESION_SECRETO` si existe; si no, `GITHUB_TOKEN`). Nunca va
  en el código, en la URL ni en los registros. Sin secrets (en local), una al azar por proceso.
- Cookie con `path=/`, `SameSite=Lax`, `Secure` en https y `max-age` = lo que le queda a la sesión. La ficha nunca va
  en la URL ni en parámetros.
- Vence a las **12 horas** de haber entrado, aunque la usen. Sin uso, según Ajustes (por defecto 12 horas).
- «Cerrar sesión» la anula en el servidor (aunque el navegador la conserve) y la borra. Cambiar o restablecer la clave,
  desactivar la cuenta o cambiarle el perfil invalida todas sus fichas.

## Cámara y códigos de barras

- El permiso de la cámara lo pide el navegador y solo se usa cuando la persona toca «Escanear con la cámara». La imagen se decodifica
  en el mismo celular; al servidor solo llega el texto del código (máximo 40 caracteres, `core/escaneo_camara.py`). No
  se graba ni se guarda ninguna imagen. Componente `@zxing/library` 0.23.0 (Apache-2.0) copiado en el repositorio, sin
  CDN; ver `THIRD_PARTY_LICENSES.md`.

## Pasos de cuenta (los hace el dueño de SAVA)

- GitHub → Settings → *Code security*: activar *Dependabot alerts*, *Dependabot security updates*, *Secret scanning* y
  *Push protection*.
- GitHub → Settings → *Branches*: proteger `main` (pedir que pasen las pruebas).
- Streamlit Cloud → *Settings → Secrets*: revisar que solo estén los secretos que la app usa.
