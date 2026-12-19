import hashlib
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from gen_common import gstin
import importlib, os, sys, csv
CASES=importlib.import_module(sys.argv[1]); OUT=sys.argv[2]; os.makedirs(OUT,exist_ok=True)
C=CASES.C; COMPANY=CASES.COMPANY; VX=CASES.VX; LED=CASES.LED; GOODS=CASES.GOODS
ME=dict(gstin=gstin(COMPANY["g"]),legal=COMPANY["legal"],trade=COMPANY["trade"])
STATES={"29":"Karnataka","27":"Maharashtra","33":"Tamil Nadu","07":"Delhi","24":"Gujarat","30":"Goa"}
V={k:gstin(v) for k,v in {
 "Sri Lakshmi Traders":"29AAKFS4521M1Z","Bharat Packaging Solutions":"29AADCB7788K1Z","Mehta Logistics":"27AABFM3344P1Z",
 "Coastal Fabrics LLP":"33AAMFC9012L1Z","Nimbus Cloud Services Pvt Ltd":"29AAGCN5566R1Z","Prakash Office Supplies":"29ABEPP1122C1Z",
 "Vardhan Electricals":"29AAEFV6677H1Z","Kaveri Printers":"29AAJFK2233D1Z","Orion Software India Pvt Ltd":"07AACCO8899F1Z",
 "Greenleaf Housekeeping":"29AAQFG4455N1Z","Swift Couriers Pvt Ltd":"29AAHCS1010J1Z","Delta Hardware Mart":"29AARFD3030E1Z",
 "Rajdhani Caterers":"29ABDFR5050G1Z","Unity Textiles Pvt Ltd":"24AAFCU7070K1Z","Annapurna Stationers":"29ACGPA6060B1Z",
 "Shree Ganesh Transport Co":"29AAKFS8080L1Z","Hotel Marine Residency":"27AAEFH1234Q1Z","Bengaluru Motors Pvt Ltd":"29AABCB4471M1Z",
 "Hotel Sea Breeze Goa":"30AAFFH7788C1Z","Prestige Club Bengaluru":"29AAATP3321K1Z",
 "Festive Gifts & Hampers":"29AAHFF5512Q1Z","Urban Interiors & Works":"29AACFU2290P1Z","Vidya School Supplies":"29ABMPV4410H1Z"}.items()}
V["Shenzhen Hualong Electronics Co"]=""
if VX: V={k:(gstin(v) if v else "") for k,v in VX.items()}
EINV={"Helix Laptops & Systems","Stratus Data Centres Pvt Ltd","ByteWorks Software Distributors","WorkNest Coworking LLP","SafeLife General Insurance Co Ltd","Nimbus Cloud Services Pvt Ltd","Orion Software India Pvt Ltd","Coastal Fabrics LLP","Unity Textiles Pvt Ltd","Sri Lakshmi Traders"}
SERV={"Urban Interiors & Works","Bengaluru Motors Pvt Ltd","Prestige Club Bengaluru","Hotel Sea Breeze Goa","Nimbus Cloud Services Pvt Ltd","Orion Software India Pvt Ltd","Swift Couriers Pvt Ltd","Mehta Logistics","Greenleaf Housekeeping","Rajdhani Caterers","Shree Ganesh Transport Co","Hotel Marine Residency"}
import calendar
PERIODS,FY,FYLABEL,LASTLBL,FILETAG,RANGE=CASES.PERIODS,CASES.FY,CASES.FYLABEL,CASES.LASTLBL,CASES.FILETAG,CASES.RANGE
def _nx(p):
    y,m=int(p[:4]),int(p[5:]); return (y+1,1) if m==12 else (y,m+1)
PER={p:(calendar.month_abbr[int(p[5:])]+"'"+p[2:4],"11-%02d-%d"%(_nx(p)[1],_nx(p)[0]),"14-%02d-%d"%(_nx(p)[1],_nx(p)[0]),calendar.month_name[int(p[5:])]+" "+p[:4]) for p in PERIODS}
MON={p:calendar.month_abbr[int(p[5:])]+"-"+p[:4] for p in PER}
def dmy(s): y,m,d=s.split("-"); return f"{d}-{m}-{y}"
def split(t,r,intra):
    tx=round(t*r/100,2); return (0.0,round(tx/2,2),round(tx/2,2)) if intra else (tx,0.0,0.0)
META={}
TB={p:{"B2B":[],"B2BA":[],"CDNR":[],"CDNRA":[],"IMPG":[]} for p in PER}; BK=[]; tax2b={}; taxbk={}
for c in C:
    g=V[c["v"]]; st=g[:2]
    def lines_for(o):
        out=[]
        for i,(t,r) in enumerate(c["lines"]):
            t=o["txb"][i] if "txb" in o else t; r=o.get("rate",r)
            intra=o.get("intra", st=="29")
            out.append((t,r)+split(t,r,intra))
        return out
    orig=None
    for e in c["b"]:
        p=e["p"]; sheet=e.get("sheet","B2B")
        rows=lines_for(e if sheet not in("B2BA","CDNRA") else {})
        if sheet=="IMPG": rows=[(t,r,round(t*r/100,2),0.0,0.0) for t,r,*_ in lines_for(e)]
        val=round(sum(x[0]+x[2]+x[3]+x[4] for x in rows),2)
        tx=sum(x[2]+x[3]+x[4] for x in rows)
        hv=[sum(x[2] for x in rows),sum(x[3] for x in rows),sum(x[4] for x in rows)]
        sign=-1 if c["doc"]=="CN" else 1
        if sheet in("B2BA","CDNRA"): tx_eff=tx-orig; hv_eff=[a-b for a,b in zip(hv,origh)]
        else: tx_eff=tx; orig=tx; origh=hv; hv_eff=hv
        key=(c['id'],p); X=META.setdefault(key,dict(h2=[0,0,0],hb=[0,0,0],inv2=None,sheet=None,t2=0,invb=None,gb=None,vch=[],tb=0))
        X['h2']=[a+sign*b for a,b in zip(X['h2'],hv_eff)]; X['inv2']=e.get('inv',c['inv']); X['sheet']=sheet; X['t2']+=sign*sum(x[0] for x in rows)
        tax2b[(c["id"],p)]=tax2b.get((c["id"],p),0)+sign*tx_eff
        src="e-Invoice" if c["v"] in EINV else ""
        irn=hashlib.sha256(f"{g}{c['inv']}{sheet}".encode()).hexdigest() if src else ""
        pername,filed,_,_=PER[p]
        pos=STATES[e.get("pos","29")]
        for t,r,ig,cg,sg in rows:
            tail=[pos,e.get("rcm","N"),r,t,ig,cg,sg,0,pername,filed,e.get("itc","Yes"),e.get("reason",""),"",src,irn,dmy(c["dt"]) if irn else ""]
            if sheet=="IMPG":
                TB[p]["IMPG"].append([dmy(c["dt"]),e["port"],c["inv"],dmy(c["dt"]),t,ig,0,"No"])
            elif sheet=="CDNRA":
                TB[p]["CDNRA"].append([e["orig_inv"],dmy(e["orig_dt"]),g,c["v"],c["inv"],e.get("note","Credit Note"),"Regular",dmy(c["dt"]),val]+tail)
            elif sheet=="CDNR":
                TB[p]["CDNR"].append([g,c["v"],e.get("inv",c["inv"]),e.get("note","Credit Note"),"Regular",dmy(c["dt"]),val]+tail)
            elif sheet=="B2BA":
                TB[p]["B2BA"].append([e["orig_inv"],dmy(e["orig_dt"]),g,c["v"],c["inv"],"Regular",dmy(c["dt"]),val]+tail)
            else:
                TB[p]["B2B"].append([g,c["v"],e.get("inv",c["inv"]),"Regular",dmy(c["dt"]),val]+tail)
    for kidx,k in enumerate(c["k"]):
        p=k["vd"][:7]; sign=-1 if c["doc"]=="CN" else 1
        gg=gstin(k["gstin"]) if "gstin" in k else g
        tt=0
        for i,(t,r) in enumerate(c["lines"]):
            t=k["txb"][i] if "txb" in k else t
            r=k.get("rate",r)
            intra=k.get("intra",(st=="29") or k.get("comp"))
            if c["v"] in("Hotel Marine Residency","Hotel Sea Breeze Goa"): intra=True
            if c["v"]=="Shenzhen Hualong Electronics Co": intra=False
            ig,cg,sg=split(t,r,intra)
            if k.get("zero"): ig,cg,sg=0.0,0.0,0.0
            tt+=ig+cg+sg
            X=META.setdefault((c['id'],p),dict(h2=[0,0,0],hb=[0,0,0],inv2=None,sheet=None,t2=0,invb=None,gb=None,vch=[],tb=0)); X['hb']=[X['hb'][0]+sign*ig,X['hb'][1]+sign*cg,X['hb'][2]+sign*sg]; X['invb']=k.get('inv',c['inv']); X['gb']=gg; X['tb']+=sign*t
            vt={"CN":"Debit Note","DN":"Purchase"}.get(c["doc"],"Purchase")
            led=("Purchase - Services" if c["v"] in SERV else "Purchase - Goods")
            if c["v"]=="Shenzhen Hualong Electronics Co": led="Purchase - Import (Bill of Entry)"
            led=LED.get(c["v"],led)
            if c["doc"]=="DN": led="Purchase - Price revision (supplier debit note)"
            BK.append(dict(cid=c["id"],kidx=kidx,per=p,vd=k["vd"],vt=vt,party=c["v"],g=gg,inv=k.get("inv",c["inv"]),idt=k.get("dt",c["dt"]),
              pos={"Hotel Marine Residency":"Maharashtra","Hotel Sea Breeze Goa":"Goa"}.get(c["v"],"Karnataka"),led=led,t=sign*t,r=r,ig=sign*ig,cg=sign*cg,sg=sign*sg,
              tot=sign*round(t+(0 if k.get("rcm","N")=="Y" else ig+cg+sg),2),rcm=k.get("rcm","N"),elig=k.get("elig",("Capital Goods" if "Capital" in LED.get(c["v"],"") else ("Inputs" if (c["v"] in GOODS if GOODS is not None else c["v"] not in SERV) else "Input Services")))))
        taxbk[(c["id"],p)]=taxbk.get((c["id"],p),0)+sign*tt
BK.sort(key=lambda x:(x["vd"],x["party"]))
n={"Purchase":0,"Debit Note":0}; seen={}
for b in BK:
    key=(b["cid"],b["kidx"])
    if key not in seen:
        n[b["vt"]]+=1
        seen[key]=f"PUR/{FY[2:]}/{n['Purchase']:04d}" if b["vt"]=="Purchase" else f"DN/{FY[2:]}/{n['Debit Note']:03d}"
    b["vn"]=seen[key]

# ---------- styles ----------
HB=PatternFill("solid",fgColor="1F3864"); HS=PatternFill("solid",fgColor="D9E1F2")
thin=Side(style="thin",color="8EA9DB"); BOX=Border(left=thin,right=thin,top=thin,bottom=thin)
W=Font(bold=True,color="FFFFFF"); B=Font(bold=True); CEN=Alignment(horizontal="center",vertical="center",wrap_text=True); NUM='#,##0.00'
def title(ws,sub,ncol):
    ws["A1"]="Goods and Services Tax - GSTR 2B"; ws["A1"].font=Font(bold=True,size=13,color="1F3864")
    ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=ncol); ws["A1"].alignment=CEN
    ws["A2"]=sub; ws["A2"].font=B; ws.merge_cells(start_row=2,start_column=1,end_row=2,end_column=ncol); ws["A2"].alignment=CEN
def hdrcell(x): x.font=W; x.fill=HB; x.alignment=CEN; x.border=BOX
def twohdr(ws,groups,r=5):
    c=1
    for g,subs in groups:
        if subs:
            ws.cell(r,c,g); ws.merge_cells(start_row=r,start_column=c,end_row=r,end_column=c+len(subs)-1)
            for i,s in enumerate(subs): ws.cell(r+1,c+i,s)
            c+=len(subs)
        else:
            ws.cell(r,c,g); ws.merge_cells(start_row=r,start_column=c,end_row=r+1,end_column=c); c+=1
    for rr in (r,r+1):
        for cc in range(1,c): hdrcell(ws.cell(rr,cc))
    ws.row_dimensions[r].height=22; ws.row_dimensions[r+1].height=42
TAIL=[("Place of supply",None),("Supply Attract Reverse Charge",None),("Rate(%)",None),("Taxable Value (₹)",None),
 ("Tax Amount",["Integrated Tax(₹)","Central Tax(₹)","State/UT Tax(₹)","Cess(₹)"]),("GSTR-1/IFF/GSTR-5 Period",None),
 ("GSTR-1/IFF/GSTR-5 Filing Date",None),("ITC Availability",None),("Reason",None),("Applicable % of Tax Rate",None),("Source",None),("IRN",None),("IRN Date",None)]
G_B2B=[("GSTIN of supplier",None),("Trade/Legal name",None),("Invoice Details",["Invoice number","Invoice type","Invoice Date","Invoice Value(₹)"])]+TAIL
G_CDN=[("GSTIN of supplier",None),("Trade/Legal name",None),("Credit note/Debit note details",["Note number","Note type","Note Supply type","Note date","Note Value (₹)"])]+TAIL
G_B2BA=[("Invoice details (Original)",["Invoice number","Invoice Date"]),("GSTIN of supplier",None),("Trade/Legal name",None),("Invoice Details (Revised)",["Invoice number","Invoice type","Invoice Date","Invoice Value(₹)"])]+TAIL
G_CDNA=[("Credit note/Debit note details (Original)",["Note number","Note date"]),("GSTIN of supplier",None),("Trade/Legal name",None),("Credit note/Debit note details (Revised)",["Note number","Note type","Note Supply type","Note date","Note Value (₹)"])]+TAIL
G_ISD=[(h,None) for h in ["Eligibility of ITC","Document type","GSTIN of ISD","Trade/Legal name","ISD document number","ISD document date","Integrated Tax(₹)","Central Tax(₹)","State/UT Tax(₹)","Cess(₹)","ISD GSTR-6 Period","ISD GSTR-6 Filing Date"]]
G_IMPG=[("Icegate Reference Date",None),("Port Code",None),("Bill of Entry Details",["Number","Date","Taxable Value","Amount of tax (₹)"]),("Integrated Tax(₹)",None),("Cess(₹)",None),("Amended (Yes)",None)]
G_IMPG=[("Icegate Reference Date",None),("Port Code",None),("Bill of Entry Details",["Number","Date","Taxable Value"]),("Amount of tax (₹)",["Integrated Tax(₹)","Cess(₹)"]),("Amended (Yes)",None)]
def T(rows,rcm,itc,note=None):
    s=[0.0]*4
    for r in rows:
        k=next(i for i,x in enumerate(r) if isinstance(x,str) and len(x)==6 and x[3]=="'")
        if r[k-7]==rcm and r[k+2]==itc and (note is None or r[3]==note):
            for i in range(4): s[i]+=r[k-4+i]
    return [round(x,2) for x in s]
def build2b(p):
    d=TB[p]; per,filed,gen,mname=PER[p]
    pf=MON[p][:3]+"-"+p[2:4]; wb=WB; ws=wb.create_sheet(f"{pf} Read me"); title(ws,"GSTR-2B: Auto-drafted ITC statement",4)
    for i,(k,v) in enumerate([("Financial Year",FY),("Tax Period",mname),("GSTIN",ME["gstin"]),("Legal Name",ME["legal"]),("Trade Name",ME["trade"]),("Date of generation",gen)],4):
        ws.cell(i,1,k).font=B; ws.cell(i,2,v)
    notes=["This statement is system generated from GSTR-1/IFF/GSTR-5/GSTR-6 filed by suppliers and import data from ICEGATE.",
     "It is static for the tax period and is generated on the 14th of the following month.",
     "ITC shown as available is subject to Sections 16, 17 and 18 of the CGST Act; the taxpayer must self-assess eligibility (e.g. blocked credits u/s 17(5)).",
     "Credit notes in Part B of 'ITC Available' are to be netted off / reversed in GSTR-3B. Amendment rows show the net differential versus the original document.",
     "Sheets: B2B, B2BA (amended invoices), B2B-CDNR (credit/debit notes), B2B-CDNRA, ECO, ECOA, ISD, ISDA, IMPG, IMPGSEZ."]
    ws.cell(11,1,"Notes").font=B
    for i,n_ in enumerate(notes,12):
        ws.cell(i,1,f"{i-11}. {n_}"); ws.merge_cells(start_row=i,start_column=1,end_row=i,end_column=4)
        ws.cell(i,1).alignment=Alignment(wrap_text=True,vertical="top"); ws.row_dimensions[i].height=32
    for c_,w_ in zip("ABCD",(26,40,30,30)): ws.column_dimensions[c_].width=w_
    Z=[0.0]*4
    A=T(d["B2B"],"N","Yes"); R=T(d["B2B"],"Y","Yes"); NA=T(d["B2B"],"N","No")
    DN=T(d["CDNR"],"N","Yes","Debit Note"); CN=T(d["CDNR"],"N","Yes","Credit Note")
    def diff(sheetname):
        out=[0.0]*4
        for c in C:
            for e in c["b"]:
                if e["p"]==p and e.get("sheet")==sheetname:
                    o=next(x for x in c["b"] if x.get("sheet","B2B") in ("B2B","CDNR"))
                    st=V[c["v"]][:2]=="29"
                    for (t,r),t0 in zip(c["lines"],o.get("txb",[x[0] for x in c["lines"]])):
                        a=split(t,r,st); b=split(t0,r,st)
                        out=[out[0]+a[0]-b[0],out[1]+a[1]-b[1],out[2]+a[2]-b[2],0]
        return [round(x,2) for x in out]
    BA=diff("B2BA"); CNA=diff("CDNRA")
    IM=[round(sum(r[5] for r in d["IMPG"]),2),0.0,0.0,0.0]
    tot=lambda *xs:[round(sum(v),2) for v in zip(*xs)]
    def summary(name,sub,sections):
        ws=wb.create_sheet(f"{pf} {name}"); title(ws,sub,8)
        for j,h in enumerate(["S.no.","Heading","GSTR-3B table","Integrated Tax (₹)","Central Tax (₹)","State/UT Tax (₹)","Cess (₹)","Advisory"],1): hdrcell(ws.cell(4,j,h))
        r=5
        for sec,items in sections:
            ws.cell(r,1,sec).font=B
            for j in range(1,9): ws.cell(r,j).fill=HS; ws.cell(r,j).border=BOX
            ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=8); r+=1
            for sn,head,tab,v,adv in items:
                for j,x in enumerate([sn,head,tab]+v+[adv],1):
                    c=ws.cell(r,j,x); c.border=BOX; c.alignment=Alignment(wrap_text=True,vertical="top")
                    if 4<=j<=7: c.number_format=NUM
                    if sn and j<=3: c.font=B
                r+=1
        for j,w in enumerate([7,48,16,17,17,17,12,60],1): ws.column_dimensions[L(j)].width=w
    summary("ITC Available",f"Summary of ITC Available — {mname}",[
     ("Part A — ITC Available: credit may be claimed in the relevant headings in GSTR-3B",[
      ("I","All other ITC - Supplies from registered persons other than reverse charge","4(A)(5)",tot(A,DN,BA),"If this is positive, credit may be availed under Table 4(A)(5) of GSTR-3B."),
      ("","   B2B - Invoices","4(A)(5)",A,""),("","   B2B - Debit notes","4(A)(5)",DN,""),("","   ECO - Documents","4(A)(5)",Z,""),
      ("","   B2B - Invoices (Amendment)","4(A)(5)",BA,""),("","   B2B - Debit notes (Amendment)","4(A)(5)",Z,""),("","   ECO - Documents (Amendment)","4(A)(5)",Z,""),
      ("II","Inward Supplies from ISD","4(A)(4)",Z,""),
      ("III","Inward Supplies liable for reverse charge","3.1(d) and 4(A)(3)",R,"Declare in Table 3.1(d) for payment of tax; credit under 4(A)(3) on payment."),
      ("","   B2B - Invoices","3.1(d) and 4(A)(3)",R,""),("IV","Import of Goods","4(A)(1)",IM,"If this is positive, credit may be availed under Table 4(A)(1) of GSTR-3B."),("","   IMPG - Import of goods from overseas","4(A)(1)",IM,""),("","   IMPGSEZ - Import of goods from SEZ","4(A)(1)",Z,"")]),
     ("Part B — ITC Reversal: credit notes to be reversed / netted off",[
      ("I","Others","4(B)(2)",tot(CN,CNA),"Credit notes should be netted off against ITC in GSTR-3B."),
      ("","   B2B - Credit notes","4(B)(2)",CN,""),("","   B2B - Credit notes (Amendment)","4(B)(2)",CNA,""),
      ("","   B2B - Credit notes (Reverse charge)","4(B)(2)",Z,""),("","   ISD - Credit notes","4(B)(2)",Z,"")])])
    summary("ITC not available",f"Summary of ITC not available — {mname}",[
     ("Part A — ITC not available",[
      ("I","All other ITC - Supplies from registered persons other than reverse charge","4(D)(2)",NA,"Such credit shall not be taken; report in Table 4(D)(2) of GSTR-3B."),
      ("","   B2B - Invoices","4(D)(2)",NA,""),("","   B2B - Debit notes","4(D)(2)",Z,""),
      ("II","Inward Supplies from ISD","4(D)(2)",Z,""),("III","Inward Supplies liable for reverse charge","3.1(d) and 4(D)(2)",Z,"")]),
     ("Part B — ITC not available (credit notes)",[("I","Others — B2B Credit notes","4(D)(2)",Z,"")])])
    summary("ITC Reversal",f"Summary of ITC Reversal — {mname}",[("Part A — ITC to be reversed",[("I","ITC reversal on account of Rule 37A","4(B)(2)",Z,"No records for this period.")])])
    summary("ITC Rejected",f"Summary of ITC Rejected — {mname}",[("Part A — Rejected records",[("I","B2B - Invoices / Notes rejected","—",Z,"No records for this period.")])])
    w={1:18,2:32,3:18,4:11,5:12,6:15,7:13,8:11,9:8,10:15,11:14,12:13,13:13,14:9,15:12,16:14,17:10,18:40,19:10,20:11,21:66,22:12}
    def detail(name,sub,groups,rows):
        ws=wb.create_sheet(f"{pf} {name}"); ncol=sum(len(s) if s else 1 for _,s in groups); title(ws,sub,ncol); twohdr(ws,groups)
        heads=[h for g,s in groups for h in (s or [g])]
        if not rows: ws.cell(7,1,"No records")
        for i,row in enumerate(rows):
            for j,v in enumerate(row,1):
                x=ws.cell(7+i,j,v); x.border=BOX
                if "₹" in heads[j-1]: x.number_format=NUM
        for j in range(1,ncol+1): ws.column_dimensions[L(j)].width=w.get(j,15)
        ws.freeze_panes="C7"
    detail("B2B","Taxable inbound supplies received from registered persons",G_B2B,d["B2B"])
    detail("B2BA","Amendments to previously filed invoices by supplier",G_B2BA,d["B2BA"])
    detail("B2B-CDNR","Debit/Credit notes (Original)",G_CDN,d["CDNR"])
    detail("B2B-CDNRA","Amendments to previously filed Credit/Debit notes by supplier",G_CDNA,d["CDNRA"])
    detail("ECO","Documents reported by ECO on which ECO is liable to pay tax u/s 9(5)",G_B2B,[])
    detail("ECOA","Amendment of documents reported by ECO u/s 9(5)",G_B2BA,[])
    detail("ISD","ISD Credits",G_ISD,[]); detail("ISDA","Amendments ISD Credits received",G_ISD,[])
    detail("IMPG","Import of goods from overseas on bill of entry",G_IMPG,d["IMPG"]); detail("IMPGSEZ","Import of goods from SEZ units / developers on bill of entry",G_IMPG,[])
    return p,len(d["B2B"]),len(d["B2BA"]),len(d["CDNR"])
WB=Workbook(); ix=WB.active; ix.title="Contents"
for p in PER: print(build2b(p))
ix["A1"]="GSTR-2B — "+ME["legal"]+" ("+ME["gstin"]+")"; ix["A1"].font=Font(bold=True,size=13)
ix["A2"]="Tax periods "+RANGE+" (FY "+FY+"). Each month's statement is a separate set of tabs prefixed with the month."
for j,h in enumerate(["Tax period","Generated on","Tabs prefix","B2B lines","B2BA lines","CDNR lines","CDNRA lines","IMPG lines"],1): hdrcell(ix.cell(4,j,h))
for i,p in enumerate(PER,5):
    for j,v in enumerate([PER[p][3],PER[p][2],MON[p][:3]+"-"+p[2:4],len(TB[p]["B2B"]),len(TB[p]["B2BA"]),len(TB[p]["CDNR"]),len(TB[p]["CDNRA"]),len(TB[p]["IMPG"])],1): ix.cell(i,j,v).border=BOX
for c_,w_ in zip("ABCDEF",(18,14,12,10,10,10)): ix.column_dimensions[c_].width=w_
WB.save(os.path.join(OUT,"gstr2b.xlsx"))

# ---------- purchase register ----------
wb=Workbook(); ws=wb.active; ws.title="Purchase Register"
ws["A1"]=ME["legal"]; ws["A1"].font=Font(bold=True,size=13)
ws["A2"]=f"GSTIN: {ME['gstin']}  |  Purchase Register (GST) for "+FYLABEL; ws["A2"].font=B
H=["Voucher Date","Voucher Type","Voucher No","Party Name","Party GSTIN","Supplier Invoice No","Supplier Invoice Date","Place of Supply","Purchase Ledger","Taxable Value","GST Rate %","IGST","CGST","SGST","Cess","Gross Total","Reverse Charge","ITC Eligibility"]
for j,h in enumerate(H,1): hdrcell(ws.cell(4,j,h))
for i,b in enumerate(BK,5):
    for j,v in enumerate([dmy(b["vd"]),b["vt"],b["vn"],b["party"],b["g"],b["inv"],dmy(b["idt"]),b["pos"],b["led"],b["t"],b["r"],b["ig"],b["cg"],b["sg"],0,b["tot"],b["rcm"],b["elig"]],1):
        x=ws.cell(i,j,v); x.border=BOX
        if j in(10,12,13,14,15,16): x.number_format=NUM
t=5+len(BK); ws.cell(t,1,"Total").font=B
for j in (10,12,13,14,15,16): x=ws.cell(t,j,f"=SUM({L(j)}5:{L(j)}{t-1})"); x.number_format=NUM; x.font=B
for j,wd in enumerate([12,12,16,30,18,18,13,13,30,14,9,12,12,12,8,14,9,18],1): ws.column_dimensions[L(j)].width=wd
ws.freeze_panes="E5"; ws.auto_filter.ref=f"A4:R{t-1}"
wb.save(os.path.join(OUT,"purchase_register.xlsx")); print("books",len(BK))

# ---------- answer key ----------
wb=Workbook(); ws=wb.active; ws.title="Expected Reconciliation"
ws["A1"]="Answer key — GSTR-2B vs Purchase Register, "+RANGE+" (do not share with the agent)"; ws["A1"].font=Font(bold=True,size=13)
H=["Period","Case ID","Supplier","Supplier GSTIN (correct)","Invoice / Note No (correct)","Document date","Doc type","In GSTR-2B this period","In books this period","Tax as per 2B (₹)","Tax as per books (₹)","Difference 2B − Books (₹)","Expected status this period","What's planted","Expected action","Status after "+LASTLBL]
for j,h in enumerate(H,1): hdrcell(ws.cell(3,j,h))
FILL={"Matched":"E2EFDA","Amendment":"E2EFDA","Probable":"FFF2CC","Mismatch":"FCE4D6","In":"DDEBF7","Duplicate":"FCE4D6"}
rows=[]
for p in PER:
    for c in C:
        if p not in c["status"]: continue
        a=round(tax2b.get((c["id"],p),0),2)+0.0; b=round(taxbk.get((c["id"],p),0),2)+0.0
        rows.append([MON[p],c["id"],c["v"],V[c["v"]],c["inv"],dmy(c["dt"]),{"CN":"Credit Note","DN":"Debit Note"}.get(c["doc"],"Invoice"),
          "Yes" if any(e["p"]==p for e in c["b"]) else "No","Yes" if any(k["vd"][:7]==p for k in c["k"]) else "No",a,b,round(a-b,2)+0.0,c["status"][p],c["scen"],c["action"],c["final"]])
for i,row in enumerate(rows,4):
    f=next((v for k,v in FILL.items() if row[12].startswith(k)),None)
    for j,v in enumerate(row,1):
        x=ws.cell(i,j,v); x.border=BOX; x.alignment=Alignment(wrap_text=True,vertical="top")
        if j in(10,11,12): x.number_format=NUM
        if f and j==13: x.fill=PatternFill("solid",fgColor=f)
for j,wd in enumerate([10,8,28,18,18,12,10,10,10,13,13,13,26,50,45,30],1): ws.column_dimensions[L(j)].width=wd
ws.freeze_panes="D4"; ws.auto_filter.ref=f"A3:P{3+len(rows)}"
# cross-period / open
s=wb.create_sheet("Cross-period and Open")
H2=["Case ID","Supplier","Invoice / Note No","Periods involved","Status by period","Status after "+LASTLBL]
for j,h in enumerate(H2,1): hdrcell(s.cell(1,j,h))
r=2
for c in C:
    if len(c["status"])>1 or c["final"]!="Closed":
        s.append([c["id"],c["v"],c["inv"],", ".join(MON[p] for p in c["status"])," | ".join(f"{MON[p]}: {v}" for p,v in c["status"].items()),c["final"]])
for j,wd in enumerate([8,28,18,22,70,40],1): s.column_dimensions[L(j)].width=wd
for row in s.iter_rows(min_row=2):
    for x in row: x.alignment=Alignment(wrap_text=True,vertical="top")
# summary by period
s=wb.create_sheet("Status Summary")
for j,h in enumerate(["Period","Expected status","No. of cases","Tax as per 2B (₹)","Tax as per books (₹)","Difference (₹)"],1): hdrcell(s.cell(1,j,h))
agg={}
for row in rows:
    a=agg.setdefault((row[0],row[12]),[0,0,0]); a[0]+=1; a[1]+=row[9]; a[2]+=row[10]
r=2
for p in PER:
    for (pp,k),(n_,a,b) in agg.items():
        if pp!=MON[p]: continue
        for j,v in enumerate([pp,k,n_,round(a,2),round(b,2),round(a-b,2)],1):
            x=s.cell(r,j,v); x.number_format=NUM if j>3 else "General"
        r+=1
    tot=[sum(v[i] for (pp,_),v in agg.items() if pp==MON[p]) for i in range(3)]
    for j,v in enumerate([MON[p],"Total",tot[0],round(tot[1],2),round(tot[2],2),round(tot[1]-tot[2],2)],1):
        x=s.cell(r,j,v); x.font=B; x.number_format=NUM if j>3 else "General"
    r+=2
for j,wd in enumerate([11,34,12,18,18,16],1): s.column_dimensions[L(j)].width=wd
wb.save(os.path.join(OUT,"answer_key.xlsx"))
for p in PER:
    print(MON[p],"2B tax",round(sum(v for (i,pp),v in tax2b.items() if pp==p),2),"books tax",round(sum(v for (i,pp),v in taxbk.items() if pp==p),2), "rows",sum(1 for r_ in rows if r_[0]==MON[p]))

# vendor master (what an ERP would export): GSTIN, legal name, state, composition flag
with open(os.path.join(OUT,"vendor_master.csv"),"w",newline="") as f:
    w=csv.writer(f); w.writerow(["supplier","gstin","state_code","composition_taxpayer"])
    for name,g in sorted(V.items()):
        w.writerow([name,g,g[:2] if g else "",("Y" if name in getattr(CASES,"COMPOSITION",set()) else "N")])
