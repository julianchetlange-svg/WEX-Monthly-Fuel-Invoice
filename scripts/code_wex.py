import pandas as pd, re, json, sys
WEX, ROSTER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
GL = {'6604':'Truck Fuel','6644':'Car Fuel','6645':'Car Repair & Tires','6711':'Overnight Shipping'}
r = pd.read_excel(ROSTER, sheet_name=0, dtype={'Asset Name':str,'Store Number':str})
r['Asset Class'] = r['Asset Class'].str.strip()
r['Store District'] = r['Store District'].str.replace(r'^Region (\d)$', r'Region 0\1', regex=True)
t = pd.read_excel(WEX, sheet_name='Transaction', dtype={'ComVehNum':str,'AcctName':str,'VIN':str})
d = t[t.Type == 12].copy()
anc = pd.read_excel(WEX, sheet_name='Ancillary')
hdr = pd.read_excel(WEX, sheet_name='Header')
ft = pd.read_excel(WEX, sheet_name='FileTrailer')
inv = pd.read_excel(WEX, sheet_name='Invoice', dtype={'InvNum':str})

def bcode(row):
    m = re.match(r'^(\d+)\s', str(row['Billing Location']))
    return m.group(1) if m else row['Store Number']
r['LocCode'] = r.apply(bcode, axis=1)

# ---- location name + region lookup
stores = r.drop_duplicates('Store Number').set_index('Store Number')
names = {}
for _, x in r.iterrows():
    m = re.match(r'^(\d+)\s+(.*)$', str(x['Billing Location']))
    if m and m.group(1) not in stores.index:
        names.setdefault(m.group(1), m.group(2).split(' - ')[0])
def loc_name(c):
    if c in stores.index: return stores.loc[c, 'Store Name']
    return names.get(c, f'Account {c}')
def loc_region(c):
    if c in stores.index: return stores.loc[c, 'Store District']
    m = re.match(r'^76(\d)$', c)
    if m: return f'Region 0{m.group(1)}'
    return 'Headquarters'

# ---- join roster
d = d.merge(r[['Asset Name','Asset Class','Asset Template Name','LocCode','Billing Location']],
            left_on='ComVehNum', right_on='Asset Name', how='left')
d['CardLoc'] = d.AcctName.str.lstrip('0').replace('', '0')
d['OnRoster'] = d['Asset Class'].notna()
d['Generic'] = d.ComVehNum.str.contains('Generic', case=False, na=False)

UNL = {'UNL','UN+','SUP','ETH','E15','UNC'}
MAINT_PRODUCTS = {'OIL','MOT','FILT','PRT','WIPR','TIRE','TIR'}
d['Maint'] = (d.SiteTranType == 'V') | d.ProductName.isin(MAINT_PRODUCTS) | (d.ProductDesc.str.contains('Repair|Tire', case=False, na=False))

flags = []
def classify(row):
    if row.OnRoster:
        cls = row['Asset Class']; basis = f"Roster: {cls} ({row['Asset Template Name']})"
    elif row.Generic:
        if row.ProductName in UNL | {'OTH','DISC','MISC'}:
            cls, basis = 'LD Vehicle', 'Generic card, unleaded product'
        else:
            cls, basis = 'Truck', 'Generic card, diesel/DEF product'
    else:
        p = str(row.ComVehNum)[:2]
        cls = 'LD Vehicle' if p in ('59','60') else 'Truck'
        basis = f'Not on roster; unit # {p}xxxx pattern'
    if row.Maint: gl = '6645'
    elif cls == 'Truck': gl = '6604'
    elif cls == 'LD Vehicle': gl = '6644'
    else: gl = 'REVIEW'
    loc = row.LocCode if row.OnRoster else row.CardLoc
    return pd.Series({'Class':cls,'Basis':basis,'GL':gl,'LocCode':loc})
d[['Class','Basis','GL','LocCodeFinal']] = d.apply(classify, axis=1)
d['LocCode'] = d['LocCodeFinal']
# ---- unit moves: before the first effective date bill to the WEX card account; from each date on, bill to that move's location
import os
MOVES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'unit_moves.csv')
moves = pd.read_csv(MOVES, dtype=str, parse_dates=['effective_date']) if os.path.exists(MOVES) else pd.DataFrame(columns=['unit','effective_date','location_code','note'])
d['TranDT'] = pd.to_datetime(d.TranDate)
d['Moved'] = d.ComVehNum.isin(set(moves.unit))
for u, mv in moves.sort_values('effective_date').groupby('unit'):
    idx = d.index[d.ComVehNum == u]
    for i in idx:
        hit = mv[mv.effective_date <= d.at[i,'TranDT']]
        d.at[i,'LocCode'] = hit.location_code.iloc[-1] if len(hit) else d.at[i,'CardLoc']
d['LocName'] = d.LocCode.map(loc_name)
d['LocDisp'] = d.LocCode.where(~d.LocCode.str.isdigit(), d.LocCode.str.zfill(3))
d['Region'] = d.LocCode.map(loc_region)
d['GLDesc'] = d.GL.map(GL)
d['Gallons'] = d.QtyPurchased.where((d.UnitOfMeasure == 'GAL') & (d.ProductName != 'DEF') & ~d.Maint, 0)

# ---- flags
for u, g in d[~d.OnRoster & ~d.Generic].groupby('ComVehNum'):
    flags.append({'type':'Leaving fleet (not on roster)','unit':u,'detail':f"Billed to card location {g.AcctName.iloc[0]}; coded {g.GL.iloc[0]} by unit-number pattern",'amount':round(g.NetTotal.sum(),2)})
for u, g in d[d.Generic].groupby('ComVehNum'):
    u6644=g[g.GL=='6644'].NetTotal.sum(); u6604=g[g.GL=='6604'].NetTotal.sum()
    flags.append({'type':'Generic card','unit':u,'detail':f"Card account {g.AcctName.iloc[0]}; unleaded ${u6644:,.2f} → 6644, diesel/DEF ${u6604:,.2f} → 6604",'amount':round(g.NetTotal.sum(),2)})
for u, g in d[d.Moved].groupby('ComVehNum'):
    note = moves[moves.unit == u].note.iloc[-1]
    parts = [f"{loc.zfill(3) if loc.isdigit() else loc} {loc_name(loc)}: ${a:,.2f}" for loc, a in g.groupby('LocCode', sort=False).NetTotal.sum().items()]
    flags.append({'type':'Unit moved','unit':u,'detail':f"{note}. Split by transaction date → " + '; '.join(parts),'amount':round(g.NetTotal.sum(),2)})
mm = d[d.OnRoster & ~d.Moved & (d.CardLoc != d.LocCode)]
for u, g in mm.groupby('ComVehNum'):
    flags.append({'type':'Card account ≠ roster location','unit':u,'detail':f"WEX card in account {g.AcctName.iloc[0]}, roster bills to {g.LocCode.iloc[0]} {g.LocName.iloc[0]} (billed per roster)",'amount':round(g.NetTotal.sum(),2)})
gt = d[(d.Class=='Truck') & d.OnRoster & d.ProductName.isin(UNL)]
for u, g in gt.groupby('ComVehNum'):
    rnd = int(((g.NetTotal % 1)==0).sum())
    flags.append({'type':'Gasoline on truck card','unit':u,'detail':f"{len(g)} gasoline purchase(s) on a Truck-class unit ({g['Asset Template Name'].iloc[0]}){f'; {rnd} in round-dollar amounts' if rnd else ''}. Coded 6604 per roster; confirm use",'amount':round(g.NetTotal.sum(),2)})
oth = d[d.ProductName.isin(['OTH'])]
for u, g in oth.groupby('ComVehNum'):
    flags.append({'type':'General merchandise','unit':u,'detail':f"{len(g)} line(s) at {g.SiteName.iloc[0]}; coded with fuel ({g.GL.iloc[0]})",'amount':round(g.NetTotal.sum(),2)})

detail = d[['TranDate','AcctName','ComVehNum','Class','Basis','Region','LocDisp','LocName','GL','GLDesc','DriverLName','DriverFName','SiteName','SiteCity','SiteState','ProductName','ProductDesc','UnitOfMeasure','QtyPurchased','NetTotal','SiteTranType']].copy()
detail['TranDate'] = pd.to_datetime(detail.TranDate).dt.strftime('%Y-%m-%d')
detail = detail.sort_values(['Region','LocDisp','GL','ComVehNum','TranDate'])

summ = (d.groupby(['Region','LocDisp','LocName','GL','GLDesc'])
          .agg(Transactions=('NetTotal','size'), Gallons=('Gallons','sum'), Amount=('NetTotal','sum'))
          .reset_index())
summ['Gallons'] = summ.Gallons.round(3); summ['Amount'] = summ.Amount.round(2)

fee = float(anc.AncAmount.sum())
feedate = pd.to_datetime(hdr.CreationDate[0]).strftime('%Y-%m-%d')
summ = pd.concat([summ, pd.DataFrame([{'Region':loc_region('735'),'LocDisp':'735','LocName':loc_name('735'),'GL':'6711','GLDesc':GL['6711'],
        'Transactions':1,'Gallons':0.0,'Amount':round(fee,2)}])], ignore_index=True)
detail = pd.concat([detail, pd.DataFrame([{'TranDate':feedate,'AcctName':str(anc.AcctName[0]),'ComVehNum':'','Class':'Account fee',
        'Basis':'WEX ancillary charge: '+str(anc.AncDesc[0]).strip(),'Region':loc_region('735'),'LocDisp':'735','LocName':loc_name('735'),
        'GL':'6711','GLDesc':GL['6711'],'ProductDesc':'WEX overnight delivery fee','QtyPurchased':1,'NetTotal':round(fee,2)}])], ignore_index=True)
period = (pd.to_datetime(hdr.BegTxnDate[0]).strftime('%b %-d, %Y'), pd.to_datetime(hdr.EndTxnDate[0]).strftime('%b %-d, %Y'))
out = {
  'period': period, 'created': pd.to_datetime(hdr.CreationDate[0]).strftime('%b %-d, %Y'),
  'invoice_total': float(ft.TotNetAmt[0]), 'coded_total': round(float(summ.Amount.sum()),2),
  'fee': {'desc': 'WEX overnight delivery' if 'OVERNIGHT' in str(anc.AncDesc[0]) else str(anc.AncDesc[0]).title(), 'amount': fee},
  'payments': float(-ft.TotPayAmt[0]),
  'invoice_num': str(inv.InvNum[0]), 'invoice_date': pd.to_datetime(inv.InvDate[0]).strftime('%b %-d, %Y'),
  'tx_count': int(len(d)), 'units': int(d.ComVehNum.nunique()),
  'summary': summ.to_dict('records'), 'flags': flags,
  'detail': detail.round({'QtyPurchased':3,'NetTotal':2}).fillna('').to_dict('records'),
}
json.dump(out, open(OUT,'w'), default=str)
print('coded', out['coded_total'], '+fee', fee, '=', round(out['coded_total']+fee,2), 'invoice', out['invoice_total'])
print(d.groupby(['GL']).NetTotal.sum().round(2))
print(d.groupby('Region').NetTotal.sum().round(2))
print('REVIEW rows', (d.GL=='REVIEW').sum(), 'locations', summ.LocDisp.nunique())
print(pd.DataFrame(flags))
print(d[d.Maint][['ComVehNum','Class','SiteName','ProductDesc','NetTotal','GL']].to_string())
print(len(set(zip(summ.LocDisp,summ.LocName,summ.Region)), ))
