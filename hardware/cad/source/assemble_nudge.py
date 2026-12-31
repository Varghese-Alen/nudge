"""Puts all parts into one Creo assembly at their design positions and exports it as STEP. Every part is drawn in place, so no moves are needed."""
import glob
import json
import os
import shutil
import time

from creo_lib import INIT, WD, js

OUT = os.environ.get('NUDGE_OUT') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NAME = 'nudge_assembly'
FILES = ['nudge_p01_tub', 'nudge_p02_frame', 'nudge_p03_window', 'nudge_p03_print_light', 'nudge_p03_print_black', 'nudge_p04_dial', 'nudge_p05_click_spring', 'nudge_p06_usb_plug', 'nudge_p07_holder',
         'nudge_b01_screen', 'nudge_b02_battery', 'nudge_b03_magnet', 'nudge_b04_board', 'nudge_b05_heat_sheet']
js(INIT)
js('G.s.ListModels().forEach(m=>{try{if(m.FileName.indexOf("tpl")<0)m.EraseWithDependencies()}catch(x){}});return 1')
for f in FILES:
    for e in glob.glob(os.path.join(WD, f + '.prt.*')):
        os.remove(e)
    shutil.copy(os.path.join(OUT, 'creo', f + '.prt'), os.path.join(WD, f + '.prt.1'))
for e in glob.glob(os.path.join(WD, NAME + '.asm*')) + glob.glob(os.path.join(WD, NAME + '.stp*')):
    os.remove(e)
js('''var s=G.s;var t=s.GetModel("tpl_asm.asm",pfcModelType.MDL_ASSEMBLY)||s.RetrieveModel(pfcModelDescriptor.CreateFromFileName("tpl_asm.asm"));
var m=t.CopyAndRetrieve("%s.asm",null);m.Display();s.GetModelWindow(m).Activate();return 1''' % NAME, 40)
time.sleep(1.5)
for f in FILES:
    js('''var p=G.s.RetrieveModel(pfcModelDescriptor.CreateFromFileName("%s.prt"));var m=pfcMatrix3D.create?pfcMatrix3D.create():new pfcMatrix3D();for(var i=0;i<4;i++)for(var j=0;j<4;j++)m.set(i,j,i==j?1:0);
    var A=G.s.GetModel("%s.asm",pfcModelType.MDL_ASSEMBLY);A.AssembleComponent(p,pfcTransform3D.Create(m));return 1''' % (f, NAME), 40)
js('var A=G.s.GetModel("%s.asm",pfcModelType.MDL_ASSEMBLY);A.Regenerate(null);A.Save();return 1' % NAME, 60)
js('G.s.GetModel("%s.asm",pfcModelType.MDL_ASSEMBLY).Export("%s.stp",pfcSTEP3DExportInstructions.Create(pfcAssemblyConfiguration.EXPORT_ASM_SINGLE_FILE,pfcGeometryFlags.Create()));return 1' % (NAME, NAME), 90)
shutil.copy(glob.glob(os.path.join(WD, NAME + '.stp*'))[0], os.path.join(OUT, 'step', NAME + '.stp'))
newest = max(glob.glob(os.path.join(WD, NAME + '.asm.*')), key=lambda q: int(q.rsplit('.', 1)[1]))
shutil.copy(newest, os.path.join(OUT, 'creo', NAME + '.asm'))
print('components', js('return G.s.GetModel("%s.asm",pfcModelType.MDL_ASSEMBLY).ListFeaturesByType(false,pfcFeatureType.FEATTYPE_COMPONENT).length' % NAME), 'of', len(FILES))
