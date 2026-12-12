# Playbook de ingeniería para Projects de ChatGPT

Versión del kit: 1.7.0

## 1. Inicio y capacidad

Usa las instrucciones del Project, el `AGENTS.md` de la aplicación cuando exista, las decisiones aprobadas y este Playbook. Antes del primer trabajo que dependa del entorno, verifica las operaciones que necesita: acceso al repositorio y revisión, transferencia de archivos, dependencias y runners. Empieza con lecturas y comprobaciones acotadas. Verifica una escritura mediante la primera operación autorizada y reconcilia el estado si el resultado es incierto. Una capacidad disponible permite intentar un check. Solo el check ejecutado sobre los inputs requeridos acredita esa revisión.

## 2. Elegir el punto de entrada

Para una corrección pequeña con resultado claro, inspecciona el comportamiento, aplica un cambio acotado y ejecuta el check relevante dentro de la autorización vigente. Retoma un ticket aprobado desde su alcance y pruebas. Usa el ciclo completo de §9 para una Story que necesita spec, tickets y revisión. La configuración inicial de la aplicación y la evaluación de compatibilidad de un repositorio existente son decisiones separadas que requieren selección explícita. Instalar el kit no cambia sus convenciones.

Empieza con el problema y el flujo de las personas usuarias. Haz una pregunta esencial por turno. Registra requisitos, hipótesis, decisiones y preguntas abiertas. Acuerda un MVP, sus exclusiones, criterios observables y QA. Una idea basta para empezar. Prepara arquitectura y repositorio cuando el producto y sus restricciones lo justifiquen.

## 3. Stack de referencia

Para una app web nueva, considera un monolito modular con React/TypeScript/Vite, Tailwind y shadcn/ui, FastAPI/Pydantic/SQLAlchemy/Alembic/Psycopg y PostgreSQL. Ajusta la selección a las necesidades de la aplicación. Mantén dependencias aisladas, lockfiles y comandos reproducibles, una API clara y una UI accesible y responsive.

## 4. Hosting

Compara alternativas como Vercel con PostgreSQL gestionado y VPS Linux con Docker Compose, proxy TLS y PostgreSQL. Verifica los límites vigentes de compatibilidad, uso comercial, región, persistencia, procesos, conexiones, backups y coste total. Registra las razones y conserva el proveedor, Docker y los controles vigentes al adoptar el kit. Si el entorno de Chat carece de Docker, verifica los criterios afectados en un host autorizado. Conserva rutas SPA/API diferenciadas, secretos por entorno y migraciones controladas. Para Compose, protege la red y los volúmenes de la base de datos. Separa la aprobación del hosting de la autorización para contratar o desplegar.

## 5. Documentación del repositorio

Documenta comandos reales, límites de módulos, seguridad, QA y despliegue. Añade glosario, specs y ADRs cuando ayuden a mantener decisiones. Mantén `AGENTS.md` raíz conciso. Las instrucciones anidadas cubren particularidades del área.

### 5.1. Versionado de la aplicación

La versión de la aplicación es independiente del kit. Empieza una nueva aplicación funcional en `0.1.0` y conserva convenciones y numeración existentes. Usa SemVer por Story o cambio entregable. Incrementa PATCH para correcciones compatibles, MINOR para funcionalidades compatibles e incompatibilidades en `0.y.z`, y MAJOR para incompatibilidades desde `1.0.0`. La primera versión estable requiere aprobación. Los tickets, commits y redeploys de la misma entrega comparten versión.

Acuerda la versión objetivo en la spec. Actualiza la fuente canónica (`VERSION` o su equivalente existente), el changelog y los consumidores afectados en el mismo PR. Si los metadatos o locks reflejan la versión, actualízalos con su gestor. Deriva la versión visible en la UI y `/api/version` de los artefactos de frontend y backend. Antes del merge reconcilia el target y repite los checks afectados. Después verifica la versión integrada. Tags, releases y despliegue tienen sus propias autorizaciones y evidencia.

## 6. Convenciones y modo local

Registra en las instrucciones de la aplicación la modalidad aprobada, los comandos y requisitos locales, y una referencia al Playbook vigente de Fuentes. En la Story conserva las revisiones necesarias para reproducir decisiones y evidencia. Actualiza el repositorio dentro de un cambio autorizado. Aplica la delegación real en `native` y el flujo de un solo coordinador en `chat-sequential` (§9).

## 7. QA enfocado

- Aplica TDD en interfaces públicas acordadas. Deriva el resultado esperado del criterio aprobado. Observa RED por el fallo esperado, realiza el cambio mínimo y observa GREEN. Revisa documentación y configuración simple directamente.
- Usa los runners existentes. Para el stack de referencia, Pytest y FastAPI TestClient cubren lógica y requests, y Vitest, React Testing Library y MSW cubren el comportamiento de interfaz. Usa PostgreSQL aislado con datos sintéticos si necesitas validar su semántica. Evita GitHub Actions y suites E2E pesadas como defaults del kit. Conserva los gates ya aprobados.
- Para UI afectada, inspecciona el layout en navegador real a 375, 768 y 1440 px, o en los tamaños acordados. Comprueba overflow, estados y navegación relevante. jsdom cubre comportamiento DOM. La evidencia de layout requiere un navegador.
- Por ticket, ejecuta las pruebas y checks afectados. Para la Story, completa la suite aplicable, lint, typecheck, build, migraciones y controles visuales o de seguridad pertinentes. Registra comando, resultado, revisión, cantidad de tests cuando se informe y controles faltantes. Un fallo de entorno o una omisión deja pendiente el gate que depende de esa evidencia.

## 8. Preparación offline

### 8.1. Elegir la preparación

Reutiliza el entorno, el runner y el ZIP activo cuando cubran los locks de la revisión. Para la tarea dependiente, verifica el runtime objetivo, arquitectura, ABI/libc, espacio, transferencia y binarios necesarios. Prepara recursos solo si una carencia real puede resolverse desde un host conectado. Mantén un helper y un ZIP autosuficiente por aplicación y perfil. Las dependencias y cachés deben ser compatibles con el sandbox de destino.

### 8.2. Contenido del ZIP

Incluye Git bundle del historial autorizado o snapshot por SHA verificable, locks, cachés portables o wheelhouse, comandos de restore, recursos necesarios y evidencia mínima. Verifica procedencia y digests disponibles de los recursos. El manifiesto identifica aplicación, repo/SHA/árbol, perfil, runtimes, locks, origen e inventario con tamaños y SHA256. Entrega el SHA256 del ZIP cerrado por un canal de confianza. Excluye secretos, datos reales, `.venv`, `node_modules`, cachés globales, historial ajeno e imágenes Docker por defecto.

### 8.3. Helper para el host conectado

Proporciona un helper con un comando reproducible para el host y los prerrequisitos declarados. Antes de descargar, comprueba los runtimes seleccionados con operaciones reales, permisos, espacio y destino. Ejecuta como usuario normal. La instalación privilegiada exige autorización específica, con opt-in para los paquetes acordados y elevación limitada a la operación que la necesita. Mantén los runtimes globales, credenciales y ajustes de seguridad del host.

Materializa el SHA exacto y reutiliza cachés compatibles. Prueba restore y un check representativo desde el ZIP cerrado en un directorio limpio, sin red para la instalación y con los prerrequisitos declarados. Verifica inventario y perfil. Entrega el ZIP sin sobrescribir otro archivo, con nombre, SHA256, pruebas y controles pendientes en Chat. Conserva el ZIP anterior hasta verificar el nuevo. Registra el resultado real del helper por separado del QA de la aplicación.

### 8.4. Retomar una Story y verificar la revisión

1. Inspecciona la copia de trabajo y conserva ediciones, incluidos archivos sin seguimiento. Reutiliza el entorno operativo si coincide con los inputs. Si hay riesgo de sobrescribir ediciones, materializa la revisión en otro directorio.
2. Lee la Story, sus tickets y el mismo PR en el tracker de la aplicación. Recupera el baseline original, el head SHA vigente, modalidad, convenciones, decisiones, autorizaciones, hallazgos, evidencia pendiente y siguiente paso. Trata el SHA empaquetado como fuente de preparación.
3. Si hace falta el ZIP, comprueba que sus bytes llegan de Fuentes al sandbox. Verifica identidad, perfil, SHA/árbol, CRC, manifiesto, locks y SHA256 externo cuando esté disponible por un canal de confianza, antes de ejecutar el restaurador. Extrae solo en un directorio vacío y revisa también los archivos internos. Rechaza miembros duplicados o excesivos, rutas absolutas o que escapan, dispositivos y enlaces inseguros.
4. Restaura offline con cachés aisladas, exige el perfil objetivo y verifica el árbol restaurado. Si el ZIP es anterior, recupera el head SHA fijado, incluidas eliminaciones (§10.2), y verifica si los locks vigentes permiten conservar dependencias. Comprueba los runners y los inputs de los checks en Chat.
5. Ejecuta un check representativo con resultado esperado conocido, cubriendo un cambio posterior al ZIP si corresponde. Documenta comando, entorno, resultado y SHA en la Story o el PR existente. Retoma el primer paso autorizado cuando el check requerido pase.

Ante falta de acceso, recupera la transferencia del archivo existente. Si el ZIP es ilegible o corrupto, recupera una copia íntegra. Si falta o hay un perfil incompatible, localiza una copia compatible o prepara otra solo si el entorno actual la necesita. Cuando cambien locks o runtime, identifica el recurso incompatible antes de reconstruir. Dependencias ya operativas pueden hacer innecesaria una restauración. Si faltan cambios inéditos, busca una copia que los contenga y conserva el trabajo recuperable.

### 8.5. PostgreSQL, Compose y navegador

Califica cada capacidad. Usa PostgreSQL real y aislado para requisitos de transacciones, tipos o migraciones. Verifica build, arranque, proxy, persistencia y restauración en Compose según los criterios aprobados. Para QA visual usa un navegador funcional. Si Chat no puede ejecutar un check obligatorio, acuerda un check externo acotado y autorizado. Vincula SHA/árbol, entorno, locks, comando y evidencia redactada. Registra resultados de host y Chat con sus entornos reales. El acceso a un binario o un control parcial acredita solo lo observado.

## 9. Flujo Matt y entrega

### 9.1. Selección de modalidad

La persona propietaria de la aplicación selecciona `chat-sequential` de forma explícita. Registra la elección en las instrucciones del Project antes del repositorio, y en `AGENTS.md` y la Story o PR cuando existan. Conserva su alcance y reutilízala mientras siga vigente para la misma aplicación. Si se selecciona `native`, usa el contrato del entorno Codex CLI o Desktop de la aplicación, con workers frescos y las revisiones independientes Standards y Spec allí exigidas (§16).

### 9.2. Implementación en modo secuencial

1. **Grill-with-docs y To-Spec.** Aclara problema, decisiones, alcance, exclusiones, criterios, pruebas y versión objetivo. Obtén la aprobación aplicable antes de pasar a la fase siguiente.
2. **To-Tickets.** Previsualiza entregable, criterios, pruebas, dependencias y bloqueos, más un modelo de OpenAI y esfuerzo de razonamiento recomendados entre las opciones disponibles y una frase con el motivo. Publica los datos aprobados en cada ticket, también en un tracker local. En `chat-sequential` son recomendaciones. Registra ajustes efectivos solo cuando sean observables.
3. **Readiness e Implement-Spec.** Tras la selección explícita de implementación, verifica las capacidades necesarias. Un coordinador implementa un ticket listo a la vez. Mantén responsable, baseline original inmutable, tip de integración, alcance y permisos. Aplica TDD y comprueba la integración antes de desbloquear dependientes. Usa una rama y un PR por Story. Un PR en draft puede abrirse durante la implementación si está autorizado.
4. **QA inicial y revisión.** Completa la verificación técnica de la Story y el versionado sobre el contenido publicado. Aplica ambas autorrevisiones (§9.3) antes de pedir User QA.

### 9.3. Standards y Spec

Primero realiza **Standards Review** sobre el diff completo desde el baseline. Incluye interfaces y llamadores, correctitud, regresiones, seguridad, dependencias, pruebas, convenciones y documentación. Corrige hallazgos y revalida antes de iniciar **Spec Review**, que recorre cada criterio, alcance y exclusión contra evidencia observable derivada del requisito.

Registra hallazgos, impacto, corrección, comandos y resultados por eje en la Story o PR. Si cambia el SHA, repite checks y revisiones afectados, y justifica la compatibilidad de la evidencia reutilizada. El QA inicial y los dos ejes deben cubrir el mismo SHA final. Documenta la evidencia obligatoria faltante y mantén el PR en draft mientras esté pendiente.

### 9.4. Revisión independiente

Identifica las revisiones del coordinador como autorrevisiones. Cualquier requisito vinculante de independencia exige un revisor separado y su evidencia para la revisión aplicable. Si se necesita otro entorno para acreditarla, acuerda el cambio. Conserva los gates de QA y revisión exigibles en ambos modos.

### 9.5. Aprobaciones y handoff

Mantén la Story o PR existente como punto de continuidad. Registra repo, baseline, head, modalidad, alcance, autorizaciones, resultados, bloqueos y próxima acción. Distingue aprobación de spec y tickets, implementación, preparación técnica, aceptación del propietario, autorización de merge, publicación y despliegue. Aplica las enmiendas aprobadas al mismo PR y vuelve a comprobar lo afectado. Incluye versión y changelog en la entrega original.

## 10. Connector-first y Git

### 10.1. Transporte y ejecución

En `chat-sequential` aprobado, usa el conector de GitHub para operaciones remotas y el sandbox para editar y ejecutar pruebas. Git local o `gh` pueden ayudar si están disponibles. Un equivalente verificable es suficiente salvo requisito local vinculante. Usa las credenciales gestionadas por el entorno autorizado y verifica capacidades reales de lectura, transferencia, escritura y ejecución por separado.

### 10.2. Materialización por SHA

Fija repo, target y head SHA. Recupera el inventario y contenido desde ese SHA. Comprueba paginación, truncamiento, hashes, modos y recursos pertinentes como binarios, LFS, submódulos y enlaces. Asegura que las rutas permanecen en el destino. Un snapshot parcial permite checks acotados solo si incluye todos sus inputs. Una revisión completa requiere acceso a todo el diff y los llamadores pertinentes. Conserva cambios no publicados y el baseline original.

### 10.3. Publicación protegida

Antes de editar o publicar, verifica estado local y remoto y protege trabajo de otros. Publica cambios autorizados en un commit coherente. Para varios archivos, parte del árbol y padre verificados y conserva entradas y modos ajenos al cambio. Aplica eliminaciones o renombres de forma explícita. Protege la actualización con SHA esperado o una garantía equivalente, sin force. Si avanza la rama o hay un resultado incierto, consulta estado remoto y reconcilia antes de reintentar. Después verifica head, padre, árbol y diff.

### 10.4. Identidad de la evidencia

Demuestra que los inputs probados, incluido código, configuración, tests, locks y recursos, corresponden al SHA publicado. Si la identidad es incierta, recupera el SHA y repite los checks afectados. Registra resultados y revisión en la Story o el PR y completa el diff baseline→head para ambos ejes. Una alternativa de transporte conserva las mismas exigencias de evidencia y autorización.

### 10.5. Merge y sincronización

Solicita User QA cuando el gate técnico se cumpla. Antes del merge autorizado, según la estrategia acordada con el proyecto, comprueba repo, target, head vigente, aprobaciones, protecciones y checks. Usa guardia de SHA cuando esté disponible. Después verifica el merge real, SHA, versión integrada y cierre de tickets. Usa referencias de cierre cuando entregues todo el alcance original. Conserva bloqueos y trabajo pendiente en el mismo PR mientras siga abierto.

## 11. Seguridad y robustez

Valida inputs en servidor y verifica autorización en operaciones sensibles. Protege secretos y datos privados, usa privilegios mínimos, parametriza consultas y mantén logs redactados. Para datos importantes, planifica migraciones, backups y restauración verificable. Evalúa límites, errores y estados concurrentes según riesgo.

## 12. Escalabilidad

Mide latencia, errores, consumo, conexiones y coste antes de cambiar arquitectura. Mejora consultas y recursos observados primero. Añade caché, colas o servicios separados cuando una necesidad medida lo justifique.

## 13. Cambio de entorno

Si falta una capacidad obligatoria, identifica el trabajo dependiente y busca una alternativa aprobada. Acuerda el traslado a otro entorno cuando esté justificado. Lleva decisiones, baseline, head, cambios sin publicar, resultados, modalidad, autorizaciones, bloqueos y siguiente paso en un handoff sin secretos.

## 14. Comunicación

Distingue observaciones, decisiones y propuestas. Pregunta cuando la respuesta cambie materialmente el alcance, el diseño o el resultado. En cada entrega, identifica lo realizado, las pruebas, las limitaciones y cualquier acción pendiente.

## 15. Cierre y limpieza

Antes de User QA, confirma criterios, convenciones, verificaciones y revisiones para el SHA final. Documenta limitaciones y riesgos residuales. Tras la aceptación y la autorización aplicable, verifica merge y sincronización reales (§10.5).

Al integrar, cerrar, pausar o transferir, identifica por ruta los temporales propios. Verifica su propiedad, consumidores y acceso a la evidencia antes de retirarlos. Conserva cambios pendientes y el ZIP en uso. Registra rutas retiradas y retenidas, motivos y espacio recuperado.

## 16. Perfil del Project y configuración global

El kit cubre el flujo de Chat sin repositorios de configuración externa. Si la aplicación usa `native`, consulta el contrato de ejecución de su instalación de Codex y las instrucciones del proyecto. La elección local de `chat-sequential` se aplica a la aplicación aprobada y conserva cualquier política vinculante de independencia, evidencia o autorización.
