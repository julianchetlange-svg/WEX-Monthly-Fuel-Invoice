import json, sys, datetime
import argparse, os
ap = argparse.ArgumentParser(); ap.add_argument('data'); ap.add_argument('template'); ap.add_argument('out')
ap.add_argument('--tag', default='report'); ap.add_argument('--src-wex', default=''); ap.add_argument('--src-roster', default='')
ap.add_argument('--invoice-pdf', default='')
ap.add_argument('--no-drivers', action='store_true', help='blank driver names in the embedded detail')
a = ap.parse_args()
data = json.load(open(a.data)); tpl = open(a.template).read()
data['file_tag'] = a.tag
import base64
data['invoice_pdf'] = base64.b64encode(open(a.invoice_pdf,'rb').read()).decode() if a.invoice_pdf and os.path.exists(a.invoice_pdf) else ''
if a.no_drivers:
    for r in data['detail']: r['DriverLName'] = ''; r['DriverFName'] = ''
period = f"{data['period'][0]} – {data['period'][1]}"
html = (tpl.replace('__DATA__', json.dumps(data, separators=(',',':')).replace('</','<\\/'))
          .replace('__PERIOD_LABEL__', period)
          .replace('__SRC_WEX__', os.path.basename(a.src_wex))
          .replace('__SRC_ROSTER__', os.path.basename(a.src_roster))
          .replace('__GENERATED__', datetime.date.today().strftime('%b %-d, %Y')))
open(a.out,'w').write(html); print(len(html))
