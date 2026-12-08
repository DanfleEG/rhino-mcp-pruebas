# -*- coding: utf-8 -*-
"""
rhino_a_ifc.py - Exporta capas de Rhino a un IFC4 que Revit abre CON geometria.

Uso: ejecutar DENTRO de Rhino (herramienta `rhino_execute_python` del MCP, o _RunPythonScript).
     Compatible con IronPython 2.7 y CPython 3. Para fijar la salida sin editar el archivo,
     definir `OUT = r'...ifc'` antes del contenido del script.

Por que existe:
  - `rhino_export_ifc` del MCP responde "exportado" pero no escribe ningun archivo.
  - Rhino 8 no trae exportador IFC.
  - Revit 2027 "Abrir IFC" descarta IfcTriangulatedFaceSet (IFC4): las piezas llegan vacias.
  Este script escribe IfcFacetedBrep (piezas cerradas) / IfcShellBasedSurfaceModel (abiertas),
  tipos que existen desde IFC2x3 y que Revit si importa. Probado 2026-12-08 con Revit 2027.4.

ponytail: geometria en triangulos planos (sin NURBS). Para curvas exactas usar un exportador IFC
real (VisualARQ, GeometryGym) o Rhino.Inside.Revit con DirectShape desde Brep.
"""
import datetime
import traceback

import System
import Rhino
from Rhino.Geometry import Brep, Extrusion, Mesh, MeshingParameters

# --- Configuracion ------------------------------------------------------------
try:
    OUT  # noqa: F821 - se puede definir antes de ejecutar
except NameError:
    OUT = r'C:\proyectos\mi-proyecto\04_intercambio\modelo.ifc'

PROYECTO = 'Cubierta organica'
NIVEL = 'Nivel 0'

# capa de Rhino -> (clase IFC, tipo predefinido, propiedades que van al Pset_RhinoMcp)
# Probadas en Revit: IFCROOF, IFCBEAM, IFCCOLUMN, IFCBUILDINGELEMENTPROXY.
# Sin probar (mismo formato de 9 atributos): IFCWALL .STANDARD., IFCSLAB .FLOOR.,
#   IFCPLATE .CURTAIN_PANEL., IFCMEMBER .MULLION.  (IfcDoor/IfcWindow NO: tienen otros atributos)
CAPAS = {
    'Cubierta': ('IFCROOF', '.FREEFORM.', {'Elemento': 'Cubierta'}),
    'Paneles': ('IFCBUILDINGELEMENTPROXY', '.ELEMENT.', {'Elemento': 'Paneles de cubierta'}),
    'Nervios': ('IFCBEAM', '.BEAM.', {'Elemento': 'Nervio', 'Canto': '0.40 m'}),
    'Columnas': ('IFCCOLUMN', '.COLUMN.', {'Elemento': 'Columna', 'Diametro': '0.25 m'}),
}
# ------------------------------------------------------------------------------

B64 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$'


def gid():
    """GlobalId IFC de 22 caracteres a partir de un GUID nuevo."""
    n = int(System.Guid.NewGuid().ToString('N'), 16)
    s = ''
    for _ in range(22):
        s = B64[int(n % 64)] + s
        n //= 64
    return s


def texto(t):
    """Cadena STEP: comillas dobladas y no-ASCII como \\X2\\HHHH\\X0\\ (acentos, enie)."""
    out = []
    for ch in t:
        o = ord(ch)
        if ch == "'":
            out.append("''")
        elif ch == '\\':
            out.append('\\\\')
        elif 32 <= o < 127:
            out.append(ch)
        else:
            out.append('\\X2\\%04X\\X0\\' % o)
    return ''.join(out)


def a_malla(geo):
    """Malla triangulada de un Brep/Extrusion/Surface/Mesh; None si no es geometria de volumen."""
    try:
        if isinstance(geo, Mesh):
            m = geo.DuplicateMesh()
        else:
            if isinstance(geo, Extrusion):
                geo = geo.ToBrep()
            elif not isinstance(geo, Brep):
                to_brep = getattr(geo, 'ToBrep', None)
                if to_brep is None:
                    return None  # curvas, puntos, textos...
                geo = to_brep()
            partes = Mesh.CreateFromBrep(geo, MeshingParameters.QualityRenderMesh)
            if not partes:
                return None
            m = Mesh()
            for p in partes:
                m.Append(p)
        m.Faces.ConvertQuadsToTriangles()
        m.Vertices.CombineIdentical(True, True)
        m.Faces.CullDegenerateFaces()
        m.Compact()
        return m if m.Faces.Count else None
    except Exception:
        return None


def exportar():
    doc = Rhino.RhinoDoc.ActiveDoc
    k = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    lines = []
    cnt = [0]

    def add(txt):
        cnt[0] += 1
        lines.append('#%d=%s;' % (cnt[0], txt))
        return '#%d' % cnt[0]

    o = add('IFCCARTESIANPOINT((0.,0.,0.))')
    z = add('IFCDIRECTION((0.,0.,1.))')
    x = add('IFCDIRECTION((1.,0.,0.))')
    ax = add('IFCAXIS2PLACEMENT3D(%s,%s,%s)' % (o, z, x))
    ctx = add("IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,%s,$)" % ax)
    body = add("IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,%s,$,.MODEL_VIEW.,$)" % ctx)
    units = [add('IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)'),
             add('IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)'),
             add('IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)'),
             add('IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.)')]
    ua = add('IFCUNITASSIGNMENT((%s))' % ','.join(units))
    proj = add("IFCPROJECT('%s',$,'%s',$,$,$,$,(%s),%s)" % (gid(), texto(PROYECTO), ctx, ua))
    lp_site = add('IFCLOCALPLACEMENT($,%s)' % ax)
    site = add("IFCSITE('%s',$,'Sitio',$,$,%s,$,$,.ELEMENT.,$,$,$,$,$)" % (gid(), lp_site))
    lp_bld = add('IFCLOCALPLACEMENT(%s,%s)' % (lp_site, ax))
    bld = add("IFCBUILDING('%s',$,'Edificio',$,$,%s,$,$,.ELEMENT.,$,$,$)" % (gid(), lp_bld))
    lp_sto = add('IFCLOCALPLACEMENT(%s,%s)' % (lp_bld, ax))
    sto = add("IFCBUILDINGSTOREY('%s',$,'%s',$,$,%s,$,$,.ELEMENT.,0.)" % (gid(), texto(NIVEL), lp_sto))
    add("IFCRELAGGREGATES('%s',$,$,$,%s,(%s))" % (gid(), proj, site))
    add("IFCRELAGGREGATES('%s',$,$,$,%s,(%s))" % (gid(), site, bld))
    add("IFCRELAGGREGATES('%s',$,$,$,%s,(%s))" % (gid(), bld, sto))

    todos = []
    informe = []
    for capa, (ent, ptype, props) in sorted(CAPAS.items()):
        idx = doc.Layers.FindByFullPath(capa, -1)
        if idx < 0:
            informe.append('%s: capa no existe, omitida' % capa)
            continue
        elems, caras, omitidos = [], 0, 0
        for i, ro in enumerate(doc.Objects.FindByLayer(doc.Layers[idx]) or []):
            m = a_malla(ro.Geometry)
            if m is None:
                omitidos += 1
                continue
            pts = [add('IFCCARTESIANPOINT((%.6f,%.6f,%.6f))' % (v.X * k, v.Y * k, v.Z * k)) for v in m.Vertices]
            faces = []
            for f in m.Faces:
                loop = add('IFCPOLYLOOP((%s,%s,%s))' % (pts[f.A], pts[f.B], pts[f.C]))
                bound = add('IFCFACEOUTERBOUND(%s,.T.)' % loop)
                faces.append(add('IFCFACE((%s))' % bound))
            caras += len(faces)
            if m.IsClosed:
                item = add('IFCFACETEDBREP(%s)' % add('IFCCLOSEDSHELL((%s))' % ','.join(faces)))
                rtype = 'Brep'
            else:
                item = add('IFCSHELLBASEDSURFACEMODEL((%s))' % add('IFCOPENSHELL((%s))' % ','.join(faces)))
                rtype = 'SurfaceModel'
            sr = add("IFCSHAPEREPRESENTATION(%s,'Body','%s',(%s))" % (body, rtype, item))
            pds = add('IFCPRODUCTDEFINITIONSHAPE($,$,(%s))' % sr)
            lp = add('IFCLOCALPLACEMENT(%s,%s)' % (lp_sto, ax))
            nombre = ro.Attributes.Name or '%s %d' % (capa, len(elems) + 1)
            elems.append(add("%s('%s',$,'%s',$,$,%s,%s,$,%s)" % (ent, gid(), texto(nombre), lp, pds, ptype)))
        if elems and props:
            pv = [add("IFCPROPERTYSINGLEVALUE('%s',$,IFCLABEL('%s'),$)" % (texto(a), texto(b))) for a, b in props.items()]
            ps = add("IFCPROPERTYSET('%s',$,'Pset_RhinoMcp',$,(%s))" % (gid(), ','.join(pv)))
            add("IFCRELDEFINESBYPROPERTIES('%s',$,$,$,(%s),%s)" % (gid(), ','.join(elems), ps))
        todos += elems
        informe.append('%s -> %s: %d elementos, %d caras, %d omitidos (curvas u otros)' % (capa, ent, len(elems), caras, omitidos))
    if todos:
        add("IFCRELCONTAINEDINSPATIALSTRUCTURE('%s',$,$,$,(%s),%s)" % (gid(), ','.join(todos), sto))

    ahora = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    nombre_archivo = OUT.replace('\\', '/').split('/')[-1]
    head = ["ISO-10303-21;", "HEADER;",
            "FILE_DESCRIPTION(('ViewDefinition [ReferenceView_V1.2]'),'2;1');",
            "FILE_NAME('%s','%s',(''),(''),'rhino_a_ifc.py','Rhino 8','');" % (texto(nombre_archivo), ahora),
            "FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;"]
    f = open(OUT, 'w')
    f.write('\n'.join(head + lines + ['ENDSEC;', 'END-ISO-10303-21;']) + '\n')
    f.close()
    informe.append('unidades del modelo -> metros: x%.6f | %d entidades | %s' % (k, cnt[0], OUT))
    return informe


try:
    print('\n'.join(exportar()))
except Exception:
    print('ERR ' + traceback.format_exc())
