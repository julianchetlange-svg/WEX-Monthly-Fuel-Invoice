# Export one sheet of a workbook to PDF with LibreOffice (headless, via UNO).
import sys, subprocess, time, uno, os
from com.sun.star.beans import PropertyValue
src, sheet, out = map(os.path.abspath, sys.argv[1:3]) if False else (os.path.abspath(sys.argv[1]), sys.argv[2], os.path.abspath(sys.argv[3]))
def P(n, v): p = PropertyValue(); p.Name = n; p.Value = v; return p
proc = subprocess.Popen(['soffice', '--headless', '--invisible', '--norestore',
    '-env:UserInstallation=file:///tmp/lo_wex', '--accept=socket,host=localhost,port=2099;urp;'])
ctx = None
for _ in range(60):
    try:
        local = uno.getComponentContext()
        res = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
        ctx = res.resolve('uno:socket,host=localhost,port=2099;urp;StarOffice.ComponentContext'); break
    except Exception: time.sleep(1)
desk = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
doc = desk.loadComponentFromURL(uno.systemPathToFileUrl(src), '_blank', 0, (P('Hidden', True),))
sheets = doc.Sheets
for n in list(sheets.ElementNames):
    if n != sheet: sheets.removeByName(n)
doc.storeToURL(uno.systemPathToFileUrl(out), (P('FilterName', 'calc_pdf_Export'),))
doc.close(True)
try: desk.terminate()
except Exception: pass
proc.wait(timeout=30)
print('wrote', out)
