# Rhino + Grasshopper + Revit con Claude: pruebas y guía del stack

Primera sesión de pruebas (2026-12-08) para armar un stack de trabajo con Claude para una arquitecta.

**Equipo usado:** Windows 11 · Rhino 8 · Revit 2027.4 (Education) con Rhino.Inside.Revit · Claude Code con el servidor MCP `rhino-mcp` en modo bridge.

---

## 1. Qué hay en este repo

| Archivo | Qué es |
|---|---|
| `cubierta_organica.3dm` | Modelo Rhino: cubierta orgánica de 30 × 20 m (loft de 5 curvas), malla de 48 paneles, 12 nervios tipo waffle y 12 columnas de Ø 25 cm, cada cosa en su capa. |
| `cubierta_parametrica.gh` | Definición de Grasshopper con sliders de largo, ancho, altura máxima y divisiones U/V. |
| `cubierta_organica_v2.ifc` | El modelo en IFC4, ya probado abriéndolo en Revit. |
| `cubierta_organica.rvt` | Proyecto de Revit creado al abrir ese IFC. |
| `herramientas/rhino_a_ifc.py` | Script que exporta capas de Rhino a un IFC que Revit abre con geometría (se ejecuta dentro de Rhino). |
| `herramientas/revisar_ifc.py` | Chequeo estructural de un IFC sin instalar nada (Python estándar). |

## 2. Qué se probó

1. Primitivas en Rhino (esfera) y captura del viewport.
2. Cubierta orgánica: loft entre 5 curvas, capa propia, validación del Brep.
3. Paneles 8 × 6 sobre la superficie y análisis de planaridad: con tolerancia de 1 mm ningún panel es plano; desvío medio de 96 mm y máximo de 434 mm en las esquinas.
4. Estructura: nervios en dos direcciones (canto 40 cm) y 12 columnas en una malla de 4 × 3.
5. Definición paramétrica en Grasshopper con sliders.
6. Paso a Revit por IFC. La primera versión llegó sin geometría; la v2 entró completa (26 elementos, 2,798 caras, con nombres y propiedades).

## 3. Lo que funciona

| Área | Herramientas | Nota |
|---|---|---|
| Geometría Rhino | `rhino_sphere`, `rhino_nurbs_curve`, `rhino_loft`, `rhino_extrude`, `rhino_cylinder` | Fiables. |
| Capas | `rhino_layer_create`, `rhino_object_move_to_layer` | Mover funciona solo si la capa ya existe. |
| Análisis | `rhino_validate_brep`, `rhino_panel_planarity`, `rhino_probe_intersection`, `rhino_object_info`, `rhino_document_units_get` | `panel_planarity` es el análisis de paneles fiable. |
| Paneles y estructura | `rhino_uv_grid_panels`, `rhino_axis_ribs` | Los nervios salen como curvas; se extruyen después. |
| Vista | `rhino_display_mode_set`, `rhino_zoom_extent`, `rhino_screenshot` | La captura sale al tamaño del panel, no al pedido. |
| Metadatos BIM | `rhino_bim_metadata_set` | Etiqueta bien; el problema está en el exportador. |
| Guardar | `rhino_save` **con ruta** | Sin ruta falla (ver abajo). |
| Python en Rhino | `rhino_execute_python` | La herramienta clave: da acceso a RhinoCommon, a la SDK de Grasshopper y a la API de Revit (solo lectura). Con ella se resolvieron casi todos los fallos. |
| Grasshopper | `gh_new_canvas`, `gh_place_slider`, `gh_add_component`, `gh_connect_many`, `gh_run`, `gh_component_list`, `gh_delete_component`, `gh_save_file` | Con las limitaciones de la sección 4. |
| Revit (lectura) | Desde `rhino_execute_python` con Rhino.Inside | Se puede contar elementos, revisar geometría y leer parámetros. |
| Revit (importar) | Archivo > Abrir > IFC con `cubierta_organica_v2.ifc` | Las categorías salen bien: IfcRoof → Cubiertas, IfcBeam → Armazón estructural, IfcColumn → Pilares, proxy → Modelos genéricos. |

## 4. Lo que no funciona y cómo sortearlo

| Problema | Síntoma | Solución |
|---|---|---|
| `rhino_interpolate_curve` | `Unknown method` | Usar `rhino_nurbs_curve` (puntos de control). |
| `rhino_object_move_to_layer` | Dice que crea la capa pero falla con `Layer not found` | Crear antes la capa con `rhino_layer_create`. |
| `rhino_panel_curvature_classify` | Resultados incoherentes | Usar `rhino_panel_planarity`. |
| `rhino_export_ifc` | Dice "exportado" pero no escribe ningún archivo | Usar `herramientas/rhino_a_ifc.py`. |
| `rhino_save` sin ruta | Guarda en un archivo llamado `_-Save.3dm` | Pasar siempre la ruta. |
| `rhino_camera_set` | Una vez dejó la vista vacía | Colocar la cámara y capturar en el mismo script con `rhino_execute_python`. |
| `gh_components_search` | Búsquedas con espacios o con filtro de categoría devuelven 0 | Buscar con una sola palabra. |
| `gh_add_component` | Con nickname no encuentra el componente; `Square` añade la función matemática; `Panel` falla siempre | Usar el nombre completo (`Surface From Points`, `Mesh Surface`, `Rectangular`). El Panel se crea con la SDK. |
| `gh_set_parameter` | Siempre `Panel not found` | Fijar los valores con la SDK de GH desde `rhino_execute_python` (y expirar el parámetro de entrada, no solo el componente). |
| `gh_connect_many` | No acepta sliders como origen | Conectar con `AddSource` desde la SDK. |
| `gh_preview_toggle` | Ignora la lista y apaga la vista previa de todo el documento | Usar la propiedad `Hidden` de cada componente desde la SDK. |
| Documento de GH | Se desactiva solo entre llamadas | Ocurre con Rhino.Inside y la ventana de GH oculta. Activar, calcular y capturar en el mismo script, o trabajar en Rhino normal con GH visible. |
| Escribir en Revit desde Claude | `outside of API context`: no se pueden crear elementos, guardar ni suscribirse a eventos | Hoy no hay forma directa. El paso a Revit es por IFC. |
| IFC con mallas IFC4 (`IfcTriangulatedFaceSet`) | Revit lo abre, pero las piezas llegan vacías | Usar caras explícitas (`IfcFacetedBrep` / `IfcShellBasedSurfaceModel`); es lo que hace `rhino_a_ifc.py`. |
| Plantillas de GH (`gh_template_list`) | Hay 4 definidas, pero ninguna trae su archivo `.gh` | No usarlas por ahora. |

**Límites del IFC actual:** la geometría va en triángulos planos, así que en Revit se ve facetada y no se puede editar como cubierta o pilar nativo. La cubierta, los paneles y los nervios son superficies sin espesor, y Revit les calcula un volumen sin sentido.

## 5. ¿Rhino y Revit por separado, o Rhino dentro de Revit?

| | Rhino 8 normal + Revit aparte | Rhino.Inside.Revit |
|---|---|---|
| Modelar con Claude | ✅ Estable; Grasshopper visible | ⚠️ GH se desactiva solo y la ventana está oculta |
| Claude escribe en Revit | ❌ | ❌ (fuera del contexto de la API) |
| Claude lee Revit | ❌ | ✅ Solo lectura |
| Paso a Revit | IFC | IFC |

**Recomendación:** para el trabajo diario, **abrir Rhino 8 y Revit por separado**. Usar Rhino.Inside solo cuando haga falta que Claude revise lo que hay en Revit.

Pendiente de verificar:
- Que el plugin `rhino-mcp` cargue y conecte en Rhino 8 normal.
- Si con los dos abiertos se puede elegir instancia con `rhino_bridge_list_instances` / `rhino_bridge_select_instance` (modelar en Rhino normal y revisar Revit con Rhino.Inside).

## 6. Forma de trabajar recomendada

1. **Crear la carpeta del proyecto** con la estructura de la sección 7 y su `CLAUDE.md`.
2. **Abrir Rhino 8** con una plantilla **en metros**. En esta prueba el documento estaba en pies y hubo que convertir todo a mano.
3. **Abrir Claude Code en la carpeta del proyecto** (`cd` a la carpeta y `claude`).
4. **Modelar por pasos cortos**, verificando cada uno: `rhino_validate_brep`, medidas y una captura.
5. **Lo paramétrico, en Grasshopper**, con la ventana de GH visible; guardar el `.gh`.
6. **Guardar el `.3dm`**, siempre con ruta.
7. **Exportar a IFC** con `herramientas/rhino_a_ifc.py` (ajustando `CAPAS` y `OUT`) y revisarlo con `herramientas/revisar_ifc.py`.
8. **En Revit:** Archivo > Abrir > IFC para editar, o Insertar > Vincular IFC para coordinar. Guardar el `.rvt` en la carpeta del proyecto. Revit avisa de que IFC4 tiene soporte parcial; con este IFC funciona igual.
9. **Hacer commit** en git y subirlo al repo privado.

Para ejecutar el exportador desde Claude:

```python
# código que se pasa a rhino_execute_python
OUT = r'C:\proyectos\2026-12-cubierta\intercambio\cubierta.ifc'
exec(open(r'C:\proyectos\2026-12-cubierta\herramientas\rhino_a_ifc.py').read())
```

## 7. Estructura del proyecto y dónde guardar

Cada proyecto en su propia carpeta, fuera de `Program Files` y sin depender de la sincronización en la nube para archivos que estén abiertos (el respaldo va por git). Por ejemplo, `C:\Users\<usuario>\proyectos\`:

```
2026-12-cubierta-organica/
├── CLAUDE.md          instrucciones para Claude: unidades, capas, convenciones
├── README.md          qué es el proyecto y su estado
├── rhino/             .3dm
├── grasshopper/       .gh
├── revit/             .rvt
├── intercambio/       .ifc, .dwg y otros exportados
├── imagenes/          capturas y renders
├── documentos/        memorias, cuadros, PDF
└── herramientas/      scripts (rhino_a_ifc.py, revisar_ifc.py)
```

Este repo de pruebas está plano; la estructura anterior es para proyectos reales.

**`CLAUDE.md` mínimo por proyecto:**

```markdown
# Proyecto: <nombre>
- Unidades: metros. Revisar las unidades del .3dm antes de modelar.
- Capas: Cubierta, Paneles, Nervios, Columnas, Muros, Losas, Ejes (una por tipo de elemento).
- Nombrar cada objeto (Columna_01, Nervio_X1...): esos nombres llegan a Revit.
- Guardar siempre con ruta explícita: rhino/<proyecto>.3dm
- Paso a Revit: herramientas/rhino_a_ifc.py -> intercambio/<proyecto>.ifc
```

**Git:** un repo privado por proyecto. El `.gitignore` excluye los respaldos de Rhino y Revit. Si un `.rvt` pasa de 50 MB conviene Git LFS; GitHub rechaza archivos de más de 100 MB.

## 8. Stack para la arquitecta

### Lo que ya está

- Claude Code con `rhino-mcp` (Rhino y Grasshopper) y Rhino.Inside.Revit instalado.
- Skills disponibles que le sirven ya:
  - **skill-creator**: para crear las skills propias de abajo.
  - **xlsx**: cuadros de superficies y cantidades.
  - **docx**: memorias descriptivas.
  - **pdf**: láminas y entregas.
  - **pptx**: presentaciones de proyecto.
  - **dataviz**: gráficos de áreas y análisis.
  - **hyperframes** y el video-kit: videos explicativos del proyecto.
  - **brainstorming**: explorar opciones de diseño antes de modelar.

### Skills a crear (propuesta)

Guardarlas en `~\.claude\skills\` (globales, para todos sus proyectos); las convenciones de cada proyecto van en su `CLAUDE.md`.

| Skill | Para qué | Contenido clave |
|---|---|---|
| `arq-nuevo-proyecto` | Arrancar un proyecto | Crea la carpeta, el `CLAUDE.md`, el `.gitignore` y el repo privado. |
| `arq-modelar` | Modelar en Rhino por lenguaje natural | Metros, capas estándar, nombres, verificación de cada paso y los arreglos de la sección 4. |
| `arq-parametrico` | Definiciones de Grasshopper con sliders | Componentes con nombre completo; valores y cables vía SDK. |
| `arq-a-revit` | Llevar el modelo a Revit | `rhino_a_ifc.py` + `revisar_ifc.py` + pasos en Revit. |
| `arq-revisar-revit` | Revisar lo que hay en Revit | Lectura con Rhino.Inside: conteos, geometría, parámetros y captura. |
| `arq-documentar` | Planos y cuadros | `rhino_make2d`, cortes, láminas, PDF, cuadros por capa o material a Excel. *(sin probar)* |
| `arq-analisis` | Soleamiento y luz natural | `rhino_sun_path`, `rhino_solar_exposure_estimate`, `rhino_daylight_factor`. *(sin probar)* |

Orden sugerido: primero `arq-modelar` y `arq-a-revit`, que ya están probadas; después documentación y análisis, cuando se hayan probado sus herramientas.

### Herramientas de `rhino-mcp` útiles para arquitectura, aún sin probar

- **Edificio:** `rhino_stack_floors`, `rhino_place_grid`, `rhino_array_*`.
- **Planos:** `rhino_make2d`, `rhino_drawing_section_cut`, `rhino_drawing_sheet_create`, `rhino_drawing_view_place`, `rhino_drawing_title_block_add`, `rhino_drawing_export_pdf`, `rhino_dimension_*`, `rhino_hatch`.
- **Cantidades:** `rhino_area`, `rhino_volume`, `rhino_object_quantity`, `rhino_schedule_by_layer`, `rhino_schedule_by_material`, `rhino_schedule_export_csv`.
- **Clima y sol:** `rhino_sun_path`, `rhino_sun_position`, `rhino_shadow_project`, `rhino_solar_exposure_estimate`, `rhino_daylight_factor`, `rhino_direct_irradiance`.
- **Materiales y render:** `rhino_material_*`, `rhino_render_*`, `rhino_turntable_render`.
- **Exportar:** `rhino_export_dxf`, `rhino_export_obj`, `rhino_export_step`.

## 9. Próximos pasos

1. Probar Rhino 8 normal con el plugin `rhino-mcp`.
2. Crear una plantilla de Rhino en metros con las capas estándar.
3. Probar las herramientas de planos y cuadros.
4. Crear `arq-modelar` y `arq-a-revit` con skill-creator.
5. Evaluar la escritura directa en Revit: Grasshopper de Rhino.Inside con la ventana visible (`Add DirectShape` desde las superficies originales, con geometría curva exacta), un exportador IFC real o un servidor MCP para Revit.
6. Reportar los fallos de la sección 4 a los autores de `rhino-mcp`.
