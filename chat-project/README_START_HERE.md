# Kit de inicio para Projects de ChatGPT

Versión del kit: 1.7.0

Usa un Project por aplicación. El kit es opcional, funciona antes de tener repositorio y no requiere instalar Codex. Su versión es independiente de la configuración de Codex y de la aplicación.

## Instalar o actualizar

1. Crea o abre el Project de la aplicación. Si quieres mantener su contexto dentro del Project, selecciona la memoria exclusiva del proyecto cuando esté disponible. [Projects en ChatGPT](https://help.openai.com/es-es/articles/10169521-projects-in-chatgpt)
2. Pega [PROJECT_INSTRUCTIONS.md](PROJECT_INSTRUCTIONS.md) en Configuración del proyecto → Instrucciones. Conserva las instrucciones locales y las aprobaciones que sigan vigentes.
3. Sube [ENGINEERING_PLAYBOOK.md](ENGINEERING_PLAYBOOK.md) a Fuentes y retira la edición anterior del Playbook. Conserva las decisiones de la aplicación y su ZIP de preparación si sigue siendo compatible.
4. Si el Project es nuevo, pega [NEW_PROJECT_KICKOFF.md](NEW_PROJECT_KICKOFF.md) como primer mensaje. Si ya hay trabajo aprobado, sigue la ruta de recuperación. Si solo hay discovery, retómalo con las decisiones existentes.
5. Conserva esta guía y el kickoff para futuras consultas.

## Elegir modalidad

La persona propietaria de la aplicación puede aprobar `chat-sequential` en la conversación o en las instrucciones locales. Puedes usar este mensaje:

> Apruebo `chat-sequential` para esta aplicación. Registra la decisión y reutilízala mientras siga vigente. Mantén las autorizaciones de entrega y cualquier requisito de revisión independiente.

Con esa aprobación, un coordinador implementa y realiza autorrevisiones Standards y Spec sobre la misma revisión. Si se exige independencia, incorpora a un revisor separado. `native` usa el contrato de Codex CLI o Desktop, incluidas las revisiones independientes aplicables. Conecta GitHub si el trabajo lo requiere y concede acceso al repositorio de la aplicación. Lee el Playbook, §§9–10, para verificar capacidades y autorizaciones.

## Retomar una Story

Abre un chat en el mismo Project y escribe «Continúa la Story actual». Las instrucciones permanentes guían la recuperación sin el kickoff. Parte de la Story y el PR existentes, sus aprobaciones, el baseline y el SHA vigente. Conserva el trabajo local que siga accesible antes de restaurar o sincronizar. Si desaparecieron cambios que quedaron fuera del repositorio y del ZIP, localiza una copia antes de intentar recuperarlos.

Verifica un check representativo en la revisión recuperada. Aprovecha un ZIP compatible de Fuentes si el entorno actual necesita restauración. Si falta una capacidad requerida, bloquea el paso dependiente y deja la revisión, el bloqueo y la próxima acción en la Story o el PR. Consulta el Playbook, §§8.4 y 10.

## Preparación offline cuando haga falta

Prueba primero el entorno y los recursos existentes. Si faltan dependencias que un host conectado puede aportar, el chat prepara un solo helper para ese host y un ZIP autosuficiente por aplicación y perfil. El helper indica comando, requisitos, perfil y SHA256 del ZIP y ensaya la restauración offline. Sube solo el ZIP de la aplicación a Fuentes y conserva el anterior hasta verificar restauración y ejecución en Chat (§8). Mantén fuera secretos, datos reales y dependencias ya instaladas. Cualquier instalación privilegiada o ejecución externa requiere su propia autorización.

La edición 1.7.0 ofrece el mismo flujo en español e inglés. Al actualizar, conserva el hosting, las herramientas, la numeración y los controles aprobados para la aplicación.
