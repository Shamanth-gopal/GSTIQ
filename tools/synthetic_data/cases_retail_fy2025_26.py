import random
random.seed(2526)
PERIODS=[f"2025-{m:02d}" for m in range(4,13)]+[f"2026-{m:02d}" for m in range(1,4)]
COMPANY=dict(g="29AABCD1234E1Z",legal="DUMMY RETAIL PRIVATE LIMITED",trade="Dummy Retail")
VX=None; LED={}; GOODS=None
COMPOSITION={"Annapurna Stationers"}
FY="2025-26"; FYLABEL="01-04-2025 to 31-03-2026"; LASTLBL="Mar-26"; FILETAG="FY 2025-26"; RANGE="April 2025 to March 2026"
C=[]
def case(cid,v,inv,dt,lines,b,k,status,scen,action,final,doc="INV"):
    C.append(dict(id=cid,v=v,inv=inv,dt=dt,lines=lines,b=b,k=k,status=status,scen=scen,action=action,final=final,doc=doc))
E=lambda p,**o: dict(p=p,**o); K=lambda vd,**o: dict(vd=vd,**o)
MT="Matched"; CL="Closed"
def rt(r,d):  # GST 2.0: from 22-09-2025 the 12% and 28% slabs go (most 12%->5%, 28%->18%)
    return {12:5,28:18}.get(r,r) if d>="2025-09-22" else r
POOL=[("Sri Lakshmi Traders","SLT/25-26/{:04d}",18),("Bharat Packaging Solutions","BPS-{}",12),("Mehta Logistics","ML/2025/{}",18),
 ("Coastal Fabrics LLP","CF/{}",5),("Kaveri Printers","KP-{}",12),("Unity Textiles Pvt Ltd","UT/25-26/{:03d}",5),
 ("Delta Hardware Mart","DHM/{ym}/{:02d}",18),("Vardhan Electricals","VE/25/{:04d}",18),("Prakash Office Supplies","POS/{}",18),("Swift Couriers Pvt Ltd","SC/{ym}/{:04d}",18)]
SEQ={"Sri Lakshmi Traders":20,"Bharat Packaging Solutions":210,"Mehta Logistics":40,"Coastal Fabrics LLP":300,"Kaveri Printers":3500,
 "Unity Textiles Pvt Ltd":10,"Delta Hardware Mart":2,"Vardhan Electricals":15,"Prakash Office Supplies":110,"Swift Couriers Pvt Ltd":30}
def nxt(v,fmt,p):
    SEQ[v]+=random.randint(5,14); return fmt.replace("{ym}",p[2:4]+p[5:]).format(SEQ[v])
def exacts(prefix,p,n=8):
    for i,(v,fmt,r) in enumerate(random.sample(POOL,n),1):
        inv=nxt(v,fmt,p); d=f"{p}-{random.randint(1,27):02d}"
        if p=="2025-09": d=f"{p}-{random.choice([random.randint(1,20),random.randint(23,29)]):02d}"
        t=random.choice(range(8000,240000,50))
        case(f"{prefix}{i:02d}",v,inv,d,[(t,rt(r,d))],[E(p)],[K(d)],{p:MT},"Exact match"+(" (new GST rate after 22-09-2025)" if d>="2025-09-22" and r in(12,28) else ""),"Claim ITC",CL)
    case(f"{prefix}{n+1:02d}","Nimbus Cloud Services Pvt Ltd",f"NCS-INV-{21000+PERIODS.index(p)*350}",f"{p}-01",[(85000,18)],[E(p)],[K(f"{p}-01")],{p:MT},"Exact match (monthly subscription, e-invoice)","Claim ITC",CL)
P=dict(zip(["apr","may","jun","jul","aug","sep","oct","nov","dec","jan","feb","mar"],PERIODS))
# ---------------- APR-25 ----------------
exacts("A",P["apr"])
case("A10","Kaveri Printers","KP-3311","2025-03-26",[(38000,12)],[E(P["apr"])],[],{P["apr"]:"In 2B only — prior FY"},"FY 2024-25 (Mar-25) invoice reported in the Apr-25 GSTR-1; booked in Mar-25 books (not in this register)","Claim now if not claimed in Mar-25 3B (time limit 30-Nov-2025); don't book again",CL)
case("A11","Annapurna Stationers","AS/25/0061","2025-04-15",[(5400,5)],[],[K("2025-04-15",comp=True)],{P["apr"]:"In books only — ITC not allowed"},"Composition supplier (bill of supply); books took CGST/SGST","Reverse ITC; expense it","Open — reverse in books")
case("A12","Shree Ganesh Transport Co","SGT/RCM/0012","2025-04-08",[(16500,5)],[E(P["apr"],rcm="Y")],[K("2025-04-08",rcm="Y")],{P["apr"]:"Matched — RCM"},"GTA reverse-charge invoice","Pay tax in 3.1(d); claim in 4(A)(3)",CL)
case("A13","Prakash Office Supplies","POS/131","2025-04-29",[(18800,18)],[E(P["may"])],[K("2025-04-29")],{P["apr"]:"In books only",P["may"]:"In 2B only — matches Apr books"},"Supplier reported the Apr invoice in its May GSTR-1","Apr: hold. May: claim","Closed in May — matched across periods")
case("A14","Coastal Fabrics LLP","CF/0318","2025-04-21",[(84000,5)],[E(P["apr"],txb=[88000]),E(P["may"],sheet="B2BA",orig_inv="CF/0318",orig_dt="2025-04-21")],[K("2025-04-21")],
 {P["apr"]:"Mismatch — value",P["may"]:"Amendment (B2BA) — now matched"},"Reported ₹88,000 in Apr (books ₹84,000); corrected in May B2BA","Apr: claim books value. May: no further ITC","Closed in May — resolved by amendment")
# ---------------- MAY-25 ----------------
exacts("M",P["may"])
case("M10","Rajdhani Caterers","RC/25/044","2025-05-16",[(21000,5)],[E(P["may"])],[K("2025-05-16",elig="Ineligible - 17(5)")],{P["may"]:"Matched — blocked ITC"},"Staff lunch catering: blocked u/s 17(5)(b)(i); portal shows ITC = Yes","Do not claim",CL)
case("M11","Orion Software India Pvt Ltd","ORN/0007","2025-05-12",[(140000,18)],[E(P["may"],inv="ORN7")],[K("2025-05-12")],{P["may"]:"Probable match — invoice no."},"Books 'ORN/0007' vs 2B 'ORN7'","Match after normalising",CL)
case("M12","Greenleaf Housekeeping","GH/0388","2025-05-09",[(17500,18)],[E(P["may"])],[K("2025-05-09",gstin="29AAQFG4455N2Z")],{P["may"]:"Mismatch — GSTIN"},"Books carry wrong GSTIN (entity code 2)","Match on PAN; fix vendor master","Open — fix GSTIN in books")
# ---------------- JUN-25 ----------------
exacts("J",P["jun"])
case("J10","Delta Hardware Mart","DHM/2506/31","2025-06-17",[(14000,12),(33000,18)],[E(P["jun"])],[K("2025-06-17")],{P["jun"]:MT},"Exact match — multi-rate invoice (12% and 18%)","Claim; match at invoice level",CL)
case("J11","Hotel Marine Residency","HMR/2025/2871","2025-06-11",[(16800,12)],[E(P["jun"],itc="No",reason="POS and supplier state are same but recipient state is different",pos="27",intra=True)],[K("2025-06-11")],
 {P["jun"]:"Matched — ITC not available"},"Mumbai hotel stay: CGST+SGST of Maharashtra; portal says ITC not available. Books claimed","Reverse in books; report in 4(D)(2)",CL)
case("J12","Unity Textiles Pvt Ltd","UT/25-26/207","2025-06-23",[(96000,5)],[E(P["jun"])],[K("2025-06-23"),K("2025-06-24")],{P["jun"]:"Duplicate in books"},"Same invoice booked twice in Jun (two vouchers, a day apart)","Reverse one voucher","Open — reverse duplicate")
case("J13","Sri Lakshmi Traders","SLT-CN-0004","2025-06-27",[(9000,18)],[E(P["jun"],sheet="CDNR")],[K("2025-06-27")],{P["jun"]:MT},"Credit note matched","Reduce ITC",CL,doc="CN")
case("J14","Swift Couriers Pvt Ltd","SC/2506/0055","2025-06-19",[(11240,18)],[E(P["jun"],txb=[11240.6])],[K("2025-06-19")],{P["jun"]:"Matched within tolerance"},"Taxable value differs by ₹0.60","Accept within tolerance",CL)
# ---------------- JUL-25 ----------------
exacts("L",P["jul"])
case("L10","Shenzhen Hualong Electronics Co","4419062","2025-07-07",[(480000,18)],[E(P["jul"],sheet="IMPG",port="INBLR4")],[K("2025-07-07")],{P["jul"]:"Matched — import (IMPG)"},"Bill of entry 4419062 in IMPG; books record BOE IGST","Claim in 4(A)(1)",CL)
case("L11","Bengaluru Motors Pvt Ltd","BMPL/SRV/0544","2025-07-15",[(38000,28)],[E(P["jul"])],[K("2025-07-15",elig="Ineligible - 17(5)")],{P["jul"]:"Matched — blocked ITC"},"Director's car service at 28% (pre-GST 2.0): blocked u/s 17(5)(ab)","Do not claim",CL)
case("L12","Kaveri Printers","KP-3602","2025-07-22",[(42000,12)],[E(P["jul"])],[K("2025-07-22",txb=[39500])],{P["jul"]:"Mismatch — value"},"Books ₹39,500 (after discount) vs 2B ₹42,000","Claim books value; ask for credit note","Open — awaiting credit note")
case("L13","Orion Software India Pvt Ltd","ORN/0011","2025-07-30",[(90000,18)],[E(P["jul"])],[K("2025-08-04")],{P["jul"]:"In 2B only — booked in Aug",P["aug"]:"In books only — matches Jul 2B"},"Jul invoice received late, booked 04-08-2025","Jul: hold unless received. Aug: claim","Closed in Aug — matched across periods")
# ---------------- AUG-25 ----------------
exacts("G",P["aug"])
case("G10","Unity Textiles Pvt Ltd","UT/25-26/215","2025-08-13",[(72000,5)],[E(P["aug"],intra=True)],[K("2025-08-13")],{P["aug"]:"Mismatch — tax head"},"Gujarat supplier charged CGST+SGST instead of IGST","Hold; supplier to amend","Open — awaiting amendment")
case("G11","Bharat Packaging Solutions","BPS-0284","2025-08-06",[(36500,12)],[E(P["aug"])],[K("2025-08-06",inv="BPS-0248")],{P["aug"]:"Probable match — invoice no."},"Typo in books 'BPS-0248' vs 'BPS-0284'","Match; fix invoice no. in books","Open — fix invoice no. in books")
case("G12","Bharat Packaging Solutions","BPS-DN-002","2025-08-20",[(3500,12)],[E(P["aug"],sheet="CDNR",note="Debit Note")],[K("2025-08-20")],{P["aug"]:MT},"Supplier debit note matched","Claim",CL,doc="DN")
case("G13","Swift Couriers Pvt Ltd","SC/2508/0091","2025-08-26",[(8800,18)],[E(P["aug"])],[],{P["aug"]:"In 2B only"},"Invoice never booked (not in books to Mar-26)","Book it, then claim","Open — not booked")
case("G14","Prestige Club Bengaluru","PCB/MEM/0402","2025-08-01",[(55000,18)],[E(P["aug"])],[K("2025-08-01",elig="Ineligible - 17(5)")],{P["aug"]:"Matched — blocked ITC"},"Club membership: blocked u/s 17(5)(b)(ii)","Do not claim",CL)
# ---------------- SEP-25 (GST 2.0 from 22-09-2025) ----------------
exacts("S",P["sep"])
case("S10","Bharat Packaging Solutions","BPS-0331","2025-09-18",[(41000,12)],[E(P["sep"])],[K("2025-09-18")],{P["sep"]:MT},"Exact match at 12% — invoice dated before 22-09-2025, old rate correct","Claim",CL)
case("S11","Bharat Packaging Solutions","BPS-0347","2025-09-26",[(39000,5)],[E(P["sep"],rate=12)],[K("2025-09-26")],{P["sep"]:"Mismatch — rate"},"Invoice dated 26-09-2025: supplier still charged old 12%; correct rate is 5% (books 5%)","Claim 5% only; ask supplier for credit note / revised invoice","Open — supplier to correct rate")
case("S12","Kaveri Printers","KP-3788","2025-09-24",[(26000,5)],[E(P["sep"])],[K("2025-09-24",rate=12)],{P["sep"]:"Mismatch — rate"},"Invoice dated 24-09-2025 at new 5%; books still booked old 12%","Claim 5% (2B); correct books rate","Open — fix rate in books")
case("S13","Vardhan Electricals","VE/25/0101","2025-09-11",[(47200,18)],[E(P["sep"])],[K("2025-09-15",dt="2025-09-15")],{P["sep"]:"Matched — date difference"},"Books carry GRN date 15-09-2025; invoice date 11-09-2025","Match; fix date",CL)
# ---------------- OCT-25 ----------------
exacts("O",P["oct"])
case("O10","Delta Hardware Mart","DHM/2502/17","2025-02-14",[(31000,18)],[E(P["oct"])],[],{P["oct"]:"In 2B only — prior FY"},"FY 2024-25 (Feb-25) invoice reported late in Oct-25; booked in Feb-25 books. Still inside the 30-Nov-2025 time limit","Claim in Oct-25 if not already claimed",CL)
case("O11","Festive Gifts & Hampers","FGH/25/1190","2025-10-15",[(64000,5)],[E(P["oct"])],[K("2025-10-15",elig="Ineligible - 17(5)")],{P["oct"]:"Matched — blocked ITC"},"Diwali gift hampers for customers and staff: blocked u/s 17(5)(h)","Do not claim",CL)
case("O12","Sri Lakshmi Traders","SLT-CN-0021","2025-10-09",[(6000,18)],[E(P["oct"],sheet="CDNR")],[K("2025-10-09")],{P["oct"]:MT},"Credit note for price reduction passed on after rate change","Reduce ITC",CL,doc="CN")
case("O13","Vardhan Electricals","VE/25/0122","2025-10-21",[(58600,18)],[E(P["oct"])],[K("2025-10-21"),K("2025-11-05")],{P["oct"]:MT,P["nov"]:"Duplicate in books — already booked in Oct"},"Booked again in Nov","Reverse Nov voucher","Open — reverse duplicate")
# ---------------- NOV-25 ----------------
exacts("N",P["nov"])
case("N10","Kaveri Printers","KP-CN-0019","2025-11-18",[(3000,5)],[E(P["nov"],sheet="CDNR",txb=[4000]),E(P["dec"],sheet="CDNRA",orig_inv="KP-CN-0019",orig_dt="2025-11-18")],[K("2025-11-18")],
 {P["nov"]:"Mismatch — value (credit note)",P["dec"]:"Amendment (CDNRA) — now matched"},"Credit note ₹4,000 in Nov 2B (books ₹3,000); corrected in Dec CDNRA","Nov: reverse at 2B value or follow up. Dec: amendment resolves","Closed in Dec — resolved by amendment",doc="CN")
case("N11","Vardhan Electricals","VE/25/0139","2025-11-12",[(41800,18)],[E(P["nov"])],[K("2025-11-12",gstin="27AAEFV6677H1Z")],{P["nov"]:"Mismatch — GSTIN"},"Books carry state code 27 instead of 29","Fix vendor master","Open — fix GSTIN in books")
case("N12","Shenzhen Hualong Electronics Co","4688213","2025-11-04",[(520000,18)],[E(P["nov"],sheet="IMPG",port="INBLR4",txb=[536000])],[K("2025-11-04")],{P["nov"]:"Mismatch — import value"},"Bill of entry value ₹5,36,000 vs books ₹5,20,000","Claim per BOE; correct books",CL)
case("N13","Mehta Logistics","ML/2025/233","2025-11-28",[(27500,18)],[E(P["dec"])],[K("2025-11-28")],{P["nov"]:"In books only",P["dec"]:"In 2B only — matches Nov books"},"Supplier reported Nov invoice in Dec GSTR-1","Nov: hold. Dec: claim","Closed in Dec — matched across periods")
# ---------------- DEC-25 ----------------
exacts("D",P["dec"])
case("D10","Kaveri Printers","KP-3204","2024-12-19",[(29000,12)],[E(P["dec"],itc="No",reason="Return filed post annual cut-off")],[],{P["dec"]:"In 2B only — ITC not available"},"FY 2024-25 invoice reported after the 30-Nov-2025 time limit u/s 16(4)","No ITC; report in 4(D)(2)",CL)
case("D11","Urban Interiors & Works","UIW/25/078","2025-12-10",[(380000,18)],[E(P["dec"])],[K("2025-12-10",elig="Ineligible - 17(5)")],{P["dec"]:"Matched — blocked ITC"},"Office fit-out works contract capitalised to building: blocked u/s 17(5)(c)/(d)","Do not claim; add GST to asset cost",CL)
case("D12","Sri Lakshmi Traders","SLT/25-26/0377","2025-12-17",[(108000,18)],[E(P["dec"],inv="SLT2526377")],[K("2025-12-17")],{P["dec"]:"Probable match — invoice no."},"Books 'SLT/25-26/0377' vs 2B 'SLT2526377'","Match after normalising",CL)
# ---------------- JAN-26 ----------------
exacts("J2",P["jan"])
case("J210","Vidya School Supplies","VSS/26/0042","2026-01-20",[(150000,5)],[E(P["jan"])],[K("2026-01-20",elig="Ineligible - 17(5)")],{P["jan"]:"Matched — blocked ITC"},"School kits for CSR project: blocked u/s 17(5)(fa)","Do not claim",CL)
case("J211","Hotel Sea Breeze Goa","HSB/26/0115","2026-01-14",[(19500,5)],[E(P["jan"],itc="No",reason="POS and supplier state are same but recipient state is different",pos="30",intra=True)],[K("2026-01-14")],
 {P["jan"]:"Matched — ITC not available"},"Goa hotel at 5% (post GST 2.0 room rate); portal says ITC not available. Books claimed","Reverse in books; 4(D)(2)",CL)
case("J212","Shree Ganesh Transport Co","SGT/RCM/0098","2026-01-09",[(18500,5)],[E(P["jan"],rcm="Y")],[K("2026-01-09",rcm="Y")],{P["jan"]:"Matched — RCM"},"GTA reverse-charge invoice","Pay tax in 3.1(d); claim in 4(A)(3)",CL)
case("J213","Delta Hardware Mart","DHM/2601/09","2026-01-16",[(36000,18)],[E(P["jan"])],[K("2026-01-16",txb=[34200])],{P["jan"]:"Mismatch — value"},"Books ₹34,200 (5% short-supply deduction) vs 2B ₹36,000","Claim books value; ask for credit note","Open — awaiting credit note")
# ---------------- FEB-26 ----------------
exacts("F",P["feb"])
case("F10","Orion Software India Pvt Ltd","ORN/0029","2026-02-27",[(98000,18)],[E(P["feb"])],[K("2026-03-03")],{P["feb"]:"In 2B only — booked in Mar",P["mar"]:"In books only — matches Feb 2B"},"Feb invoice booked 03-03-2026","Feb: hold unless received. Mar: claim","Closed in Mar — matched across periods")
case("F11","Delta Hardware Mart","DHM/2602/14","2026-02-12",[(22000,5),(48000,18)],[E(P["feb"])],[K("2026-02-12")],{P["feb"]:MT},"Exact match — multi-rate invoice under the new slabs (5% and 18%)","Claim; match at invoice level",CL)
case("F12","Greenleaf Housekeeping","GH/0611","2026-02-11",[(18500,18)],[E(P["feb"])],[],{P["feb"]:"In 2B only"},"Invoice never booked","Book it, then claim","Open — not booked")
case("F13","Bharat Packaging Solutions","BPS-DN-009","2026-02-23",[(4200,5)],[E(P["feb"],sheet="CDNR",note="Debit Note")],[K("2026-02-23")],{P["feb"]:MT},"Supplier debit note matched","Claim",CL,doc="DN")
# ---------------- MAR-26 (year end) ----------------
exacts("R",P["mar"])
case("R10","Kaveri Printers","KP-4990","2026-03-27",[(41000,5)],[],[K("2026-03-27")],{P["mar"]:"In books only"},"Year-end invoice; supplier reports it in its Apr-26 GSTR-1","Hold; claim when it appears in the Apr-26 GSTR-2B","Open — expected in Apr-26 2B (FY 2026-27)")
case("R11","Sri Lakshmi Traders","SLT/25-26/0455","2026-03-30",[(76000,18)],[E(P["mar"])],[],{P["mar"]:"In 2B only — timing"},"Mar invoice received in April; booked in FY 2026-27 books","Claim only if goods received by 31-03-2026; else in Apr-26","Open — booked in next FY")
case("R12","Nimbus Cloud Services Pvt Ltd","PROV/MAR26/CLOUD","2026-03-31",[(42000,18)],[],[K("2026-03-31")],{P["mar"]:"In books only — ITC not allowed"},"Year-end provision for March usage booked with GST, no tax invoice yet","No ITC without an invoice (Sec 16(2)(a)); reverse the GST in the provision","Open — reverse in books")
case("R13","Rajdhani Caterers","RC/26/021","2026-03-20",[(26000,5)],[E(P["mar"])],[K("2026-03-20",elig="Ineligible - 17(5)")],{P["mar"]:"Matched — blocked ITC"},"Year-end team dinner: blocked u/s 17(5)(b)(i)","Do not claim",CL)
case("R14","Coastal Fabrics LLP","CF/0722","2026-03-12",[(132000,5)],[E(P["mar"],inv="CF/722")],[K("2026-03-12")],{P["mar"]:"Probable match — invoice no."},"Books 'CF/0722' vs 2B 'CF/722'","Match after normalising",CL)
