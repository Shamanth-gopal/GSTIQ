import random
random.seed(2627)
PERIODS=[f"2026-{m:02d}" for m in range(4,12)]
FY="2026-27"; FYLABEL="01-04-2026 to 30-11-2026"; LASTLBL="Nov-26"; FILETAG="DummyTech Apr-Nov 2026"; RANGE="April 2026 to November 2026"
COMPANY=dict(g="29AAKCD5678F1Z",legal="DUMMY TECH SOLUTIONS PRIVATE LIMITED",trade="DummyTech")
VX={"Helix Laptops & Systems":"29AAHFH2201K1Z","ByteWorks Software Distributors":"07AADCB6634M1Z","Stratus Data Centres Pvt Ltd":"27AAKCS8812D1Z",
 "TalentBridge HR Services":"29AAJFT5520L1Z","SecureNet Firewall Solutions":"33AAPFS3381C1Z","Prakash Office Supplies":"29ABEPP1122C1Z",
 "Swift Couriers Pvt Ltd":"29AAHCS1010J1Z","Greenleaf Housekeeping":"29AAQFG4455N1Z","Kaveri Printers":"29AAJFK2233D1Z","Apex Telecom Ltd":"29AABCA7745R1Z",
 "PowerGrid UPS Services":"29AAOFP6612E1Z","Nimbus Cloud Services Pvt Ltd":"29AAGCN5566R1Z","WorkNest Coworking LLP":"29AAEFW9034G1Z",
 "SafeLife General Insurance Co Ltd":"29AABCS4471P1Z","Khanna & Associates (Advocates)":"29AAKFK7781N1Z","Rajdhani Caterers":"29ABDFR5050G1Z",
 "Hotel Marine Residency":"27AAEFH1234Q1Z","Unity Textiles Pvt Ltd":"24AAFCU7070K1Z","Shieldforce Security Services":"29AAXFS2290B1Z",
 "Metro Fleet Cabs":"29AAMFM6651J1Z","Festive Gifts & Hampers":"29AAHFF5512Q1Z","Urban Interiors & Works":"29AACFU2290P1Z","Annapurna Snacks & Pantry":"29ACGPA6060B1Z",
 "Orion Software India Pvt Ltd":"07AACCO8899F1Z","Lumen Analytics Inc (USA)":"","Formosa Compute Co Ltd (Taiwan)":"","Adv. S Ramesh (Advocate)":"","R Iyer (Independent Director)":"","K Venkatesh (Landlord, unregistered)":""}
LED={"Helix Laptops & Systems":"IT Equipment (Capital)","ByteWorks Software Distributors":"Software Licences","Stratus Data Centres Pvt Ltd":"Cloud & Hosting",
 "TalentBridge HR Services":"Recruitment Fees","SecureNet Firewall Solutions":"IT Security Services","Prakash Office Supplies":"Printing & Stationery",
 "Swift Couriers Pvt Ltd":"Courier","Greenleaf Housekeeping":"Housekeeping","Kaveri Printers":"Printing & Stationery","Apex Telecom Ltd":"Internet & Telecom",
 "PowerGrid UPS Services":"Repairs & AMC","Nimbus Cloud Services Pvt Ltd":"Cloud & Hosting","WorkNest Coworking LLP":"Office Rent",
 "SafeLife General Insurance Co Ltd":"Employee Insurance","Khanna & Associates (Advocates)":"Professional Fees - Legal","Rajdhani Caterers":"Staff Welfare",
 "Hotel Marine Residency":"Travel & Stay","Unity Textiles Pvt Ltd":"Marketing - Merchandise","Shieldforce Security Services":"Security Services",
 "Metro Fleet Cabs":"Employee Transport","Festive Gifts & Hampers":"Gifts","Urban Interiors & Works":"Leasehold Improvements (Capital)","Annapurna Snacks & Pantry":"Staff Welfare",
 "Orion Software India Pvt Ltd":"Software Development Services","Lumen Analytics Inc (USA)":"Software Subscriptions (Import of Services)","Formosa Compute Co Ltd (Taiwan)":"IT Equipment (Capital) - Import",
 "Adv. S Ramesh (Advocate)":"Professional Fees - Legal","R Iyer (Independent Director)":"Director Sitting Fees","K Venkatesh (Landlord, unregistered)":"Office Rent"}
GOODS={"Helix Laptops & Systems","Prakash Office Supplies","Kaveri Printers","Unity Textiles Pvt Ltd","Festive Gifts & Hampers","Annapurna Snacks & Pantry","Formosa Compute Co Ltd (Taiwan)"}
COMPOSITION={"Annapurna Snacks & Pantry"}
C=[]
def case(cid,v,inv,dt,lines,b,k,status,scen,action,final,doc="INV"):
    C.append(dict(id=cid,v=v,inv=inv,dt=dt,lines=lines,b=b,k=k,status=status,scen=scen,action=action,final=final,doc=doc))
E=lambda p,**o: dict(p=p,**o); K=lambda vd,**o: dict(vd=vd,**o)
MT="Matched"; CL="Closed"
POOL=[("Helix Laptops & Systems","HLS/26-27/{:04d}"),("ByteWorks Software Distributors","BWSD/{:05d}"),("Stratus Data Centres Pvt Ltd","SDC/INV/{:05d}"),
 ("TalentBridge HR Services","TB/26/{:04d}"),("SecureNet Firewall Solutions","SNF/{:04d}"),("Prakash Office Supplies","POS/{}"),("Swift Couriers Pvt Ltd","SC/{ym}/{:04d}"),
 ("Greenleaf Housekeeping","GH/{:04d}"),("Kaveri Printers","KP-{}"),("Apex Telecom Ltd","ATL/{ym}/{:06d}"),("PowerGrid UPS Services","PUS/{:04d}")]
SEQ={v:random.randint(10,300) for v,_ in POOL}; SEQ["Apex Telecom Ltd"]=104500; SEQ["ByteWorks Software Distributors"]=20100; SEQ["Stratus Data Centres Pvt Ltd"]=8800
AMT={"Helix Laptops & Systems":(180000,900000),"ByteWorks Software Distributors":(60000,420000),"Stratus Data Centres Pvt Ltd":(150000,380000),"TalentBridge HR Services":(45000,260000),
 "SecureNet Firewall Solutions":(40000,160000),"Prakash Office Supplies":(4000,30000),"Swift Couriers Pvt Ltd":(3000,15000),"Greenleaf Housekeeping":(38000,52000),
 "Kaveri Printers":(5000,40000),"Apex Telecom Ltd":(28000,36000),"PowerGrid UPS Services":(9000,45000)}
def nxt(v,fmt,p):
    SEQ[v]+=random.randint(3,12); return fmt.replace("{ym}",p[2:4]+p[5:]).format(SEQ[v])
def exacts(prefix,p,n=8):
    for i,(v,fmt) in enumerate(random.sample(POOL,n),1):
        d=f"{p}-{random.randint(2,26):02d}"; lo,hi=AMT[v]
        case(f"{prefix}{i:02d}",v,nxt(v,fmt,p),d,[(random.randrange(lo,hi,50),18)],[E(p)],[K(d)],{p:MT},"Exact match","Claim ITC",CL)
    case(f"{prefix}{n+1:02d}","Nimbus Cloud Services Pvt Ltd",f"NCS-INV-{41000+PERIODS.index(p)*390}",f"{p}-01",[(325000+PERIODS.index(p)*8500,18)],[E(p)],[K(f"{p}-01")],{p:MT},"Exact match (monthly cloud bill, e-invoice)","Claim ITC",CL)
    case(f"{prefix}{n+2:02d}","WorkNest Coworking LLP",f"WN/26-27/{1100+PERIODS.index(p)*37}",f"{p}-01",[(410000,18)],[E(p)],[K(f"{p}-01")],{p:MT},"Exact match (monthly coworking rent)","Claim ITC",CL)
P=dict(zip(["apr","may","jun","jul","aug","sep","oct","nov"],PERIODS))
IMPSVC="RCM — import of services (not in 2B)"
# ---------------- APR ----------------
exacts("A",P["apr"])
case("A11","Stratus Data Centres Pvt Ltd","SDC/INV/08744","2026-03-28",[(212000,18)],[E(P["apr"])],[],{P["apr"]:"In 2B only — prior FY"},"FY 2025-26 (Mar-26) invoice reported in the Apr-26 GSTR-1; booked in Mar-26 books (not in this register)","Claim in Apr-26 if not claimed in Mar-26 (time limit 30-Nov-2026)",CL)
case("A12","Formosa Compute Co Ltd (Taiwan)","6105527","2026-04-10",[(2450000,18)],[E(P["apr"],sheet="IMPG",port="INBLR4")],[K("2026-04-10")],{P["apr"]:"Matched — import (IMPG)"},"Import of 60 developer laptops: bill of entry 6105527 in IMPG","Claim IGST in 4(A)(1)",CL)
case("A13","Lumen Analytics Inc (USA)","LA-2026-0411","2026-04-05",[(640000,18)],[],[K("2026-04-05",rcm="Y")],{P["apr"]:IMPSVC},"Quarterly analytics SaaS from a US vendor: import of services, IGST under reverse charge (Sec 5(3) IGST Act). Never appears in GSTR-2B","Pay IGST in cash in 3.1(d); claim in 4(A)(2). Raise self-invoice",CL)
case("A14","SafeLife General Insurance Co Ltd","SLGI/GMC/26/0193","2026-04-15",[(1260000,18)],[E(P["apr"])],[K("2026-04-15",elig="Ineligible - 17(5)")],{P["apr"]:"Matched — blocked ITC"},"Annual group health insurance for employees: blocked u/s 17(5)(b)(i) (not required by any law here); portal shows ITC = Yes","Do not claim; report in 4(A)(5) and reverse in 4(B)(1)",CL)
case("A15","TalentBridge HR Services","TB/26/0420","2026-04-29",[(186000,18)],[E(P["may"])],[K("2026-04-29")],{P["apr"]:"In books only",P["may"]:"In 2B only — matches Apr books"},"Supplier reported the Apr invoice in its May GSTR-1","Apr: hold. May: claim","Closed in May — matched across periods")
case("A16","Stratus Data Centres Pvt Ltd","SDC/INV/08901","2026-04-20",[(240000,18)],[E(P["apr"],txb=[264000]),E(P["may"],sheet="B2BA",orig_inv="SDC/INV/08901",orig_dt="2026-04-20")],[K("2026-04-20")],
 {P["apr"]:"Mismatch — value",P["may"]:"Amendment (B2BA) — now matched"},"Colocation invoice reported at ₹2,64,000 in Apr (books ₹2,40,000 — rack credit agreed); corrected in May B2BA","Apr: claim books value. May: amendment resolves","Closed in May — resolved by amendment")
# ---------------- MAY ----------------
exacts("M",P["may"])
case("M11","Adv. S Ramesh (Advocate)","SR/2026/018","2026-05-14",[(75000,18)],[],[K("2026-05-14",rcm="Y",intra=True)],{P["may"]:"RCM — legal services (not in 2B)"},"Individual advocate (unregistered): legal services to a business entity are under reverse charge","Pay CGST+SGST in 3.1(d); claim in 4(A)(3). Raise self-invoice",CL)
case("M12","Khanna & Associates (Advocates)","KA/26/0077","2026-05-20",[(220000,18)],[E(P["may"],rcm="Y")],[K("2026-05-20",rcm="Y")],{P["may"]:"Matched — RCM"},"Registered law firm reported the invoice with reverse charge = Y","Pay in 3.1(d); claim in 4(A)(3)",CL)
case("M13","ByteWorks Software Distributors","BWSD/20188","2026-05-08",[(315000,18)],[E(P["may"],inv="BWSD20188")],[K("2026-05-08")],{P["may"]:"Probable match — invoice no."},"Books 'BWSD/20188' vs 2B 'BWSD20188'","Match after normalising",CL)
case("M14","Greenleaf Housekeeping","GH/0702","2026-05-31",[(46500,18)],[E(P["may"])],[K("2026-05-31",gstin="29AAQFG4455N2Z")],{P["may"]:"Mismatch — GSTIN"},"Books carry wrong GSTIN (entity code 2)","Match on PAN; fix vendor master","Open — fix GSTIN in books")
# ---------------- JUN ----------------
exacts("J",P["jun"])
case("J11","R Iyer (Independent Director)","RI/SF/2026-01","2026-06-26",[(150000,18)],[],[K("2026-06-26",rcm="Y",intra=True)],{P["jun"]:"RCM — director sitting fees (not in 2B)"},"Sitting fees to an independent (non-employee) director: reverse charge","Pay CGST+SGST in 3.1(d); claim in 4(A)(3)",CL)
case("J12","Rajdhani Caterers","RC/26/066","2026-06-19",[(88000,5)],[E(P["jun"])],[K("2026-06-19",elig="Ineligible - 17(5)")],{P["jun"]:"Matched — blocked ITC"},"Team offsite catering: blocked u/s 17(5)(b)(i); portal shows ITC = Yes","Do not claim",CL)
case("J13","Hotel Marine Residency","HMR/2026/3390","2026-06-10",[(21000,5)],[E(P["jun"],itc="No",reason="POS and supplier state are same but recipient state is different",pos="27",intra=True)],[K("2026-06-10")],
 {P["jun"]:"Matched — ITC not available"},"Mumbai client-visit hotel stay with CGST+SGST of Maharashtra; portal says ITC not available. Books claimed","Reverse in books; report in 4(D)(2)",CL)
case("J14","Helix Laptops & Systems","HLS-CN-0031","2026-06-24",[(54000,18)],[E(P["jun"],sheet="CDNR")],[K("2026-06-24")],{P["jun"]:MT},"Credit note for 3 returned monitors","Reduce ITC",CL,doc="CN")
case("J15","SecureNet Firewall Solutions","SNF/0612","2026-06-15",[(128000,18)],[E(P["jun"])],[K("2026-06-15"),K("2026-07-02")],{P["jun"]:MT,P["jul"]:"Duplicate in books — already booked in Jun"},"Firewall renewal booked again in Jul","Reverse Jul voucher","Open — reverse duplicate")
# ---------------- JUL ----------------
exacts("L",P["jul"])
case("L11","Lumen Analytics Inc (USA)","LA-2026-0702","2026-07-03",[(640000,18)],[],[K("2026-07-03",rcm="N",zero=True)],{P["jul"]:"RCM liability not booked"},"Import of services booked at invoice value with no IGST under reverse charge","Book IGST ₹1,15,200 under RCM; pay in 3.1(d); claim in 4(A)(2)","Open — book RCM liability")
case("L12","Shieldforce Security Services","SSS/26/0381","2026-07-08",[(96000,18)],[E(P["jul"],rcm="Y")],[K("2026-07-08")],{P["jul"]:"Mismatch — RCM flag"},"Security agency is a partnership firm (not a body corporate): reverse charge applies and supplier reported RCM = Y. Books booked it as forward charge and took ITC","Pay tax in cash in 3.1(d); reverse the forward-charge entry; claim in 4(A)(3) after payment","Open — fix RCM in books")
case("L13","Orion Software India Pvt Ltd","ORN/0072","2026-07-30",[(118000,18)],[E(P["jul"])],[K("2026-08-04")],{P["jul"]:"In 2B only — booked in Aug",P["aug"]:"In books only — matches Jul 2B"},"Jul invoice booked 04-08-2026","Jul: hold unless received. Aug: claim","Closed in Aug — matched across periods")
case("L14","TalentBridge HR Services","TB/26/0517","2026-07-22",[(240000,18)],[E(P["jul"])],[K("2026-07-22",txb=[216000])],{P["jul"]:"Mismatch — value"},"Books ₹2,16,000 (10% fee rebate for early joiner exit) vs 2B ₹2,40,000","Claim books value; ask for credit note","Open — awaiting credit note")
case("L15","Unity Textiles Pvt Ltd","UT/26-27/144","2026-07-17",[(84000,5)],[E(P["jul"],rate=12)],[K("2026-07-17")],{P["jul"]:"Mismatch — rate"},"Branded T-shirts for a hiring event: supplier charged 12%, a slab that no longer exists; textiles are 5%. Books 5%","Claim 5% only; ask supplier for a revised invoice","Open — supplier to correct rate")
# ---------------- AUG ----------------
exacts("G",P["aug"])
case("G11","K Venkatesh (Landlord, unregistered)","KV/RENT/AUG26","2026-08-01",[(180000,18)],[],[K("2026-08-01",rcm="Y",intra=True)],{P["aug"]:"RCM — rent from unregistered landlord (not in 2B)"},"Overflow office rented from an unregistered individual: reverse charge on renting of commercial property","Pay CGST+SGST in 3.1(d); claim in 4(A)(3); raise self-invoice",CL)
case("G12","ByteWorks Software Distributors","BWSD/20341","2026-08-12",[(268000,18)],[E(P["aug"],intra=True)],[K("2026-08-12")],{P["aug"]:"Mismatch — tax head"},"Delhi supplier charged CGST+SGST instead of IGST","Hold; supplier to amend","Open — awaiting amendment")
case("G13","Helix Laptops & Systems","HLS/26-27/0681","2026-08-19",[(412000,18)],[E(P["aug"])],[K("2026-08-19",inv="HLS/26-27/0618")],{P["aug"]:"Probable match — invoice no."},"Typo in books 'HLS/26-27/0618' vs 'HLS/26-27/0681'","Match; fix invoice no.","Open — fix invoice no. in books")
case("G14","Apex Telecom Ltd","ATL-DN-0042","2026-08-25",[(6500,18)],[E(P["aug"],sheet="CDNR",note="Debit Note")],[K("2026-08-25")],{P["aug"]:MT},"Supplier debit note (bandwidth upgrade, pro-rata)","Claim",CL,doc="DN")
case("G15","Swift Couriers Pvt Ltd","SC/2608/0441","2026-08-27",[(9200,18)],[E(P["aug"])],[],{P["aug"]:"In 2B only"},"Invoice never booked","Book it, then claim","Open — not booked")
# ---------------- SEP ----------------
exacts("S",P["sep"])
case("S11","SecureNet Firewall Solutions","SNF-CN-0009","2026-09-22",[(18000,18)],[E(P["sep"],sheet="CDNR",txb=[24000]),E(P["oct"],sheet="CDNRA",orig_inv="SNF-CN-0009",orig_dt="2026-09-22")],[K("2026-09-22")],
 {P["sep"]:"Mismatch — value (credit note)",P["oct"]:"Amendment (CDNRA) — now matched"},"SLA credit note ₹24,000 in Sep 2B (books ₹18,000); corrected in Oct CDNRA","Sep: reverse at 2B value or follow up. Oct: amendment resolves","Closed in Oct — resolved by amendment",doc="CN")
case("S12","Prakash Office Supplies","POS/0488","2026-09-14",[(12840,18)],[E(P["sep"],txb=[12840.8])],[K("2026-09-14")],{P["sep"]:"Matched within tolerance"},"Taxable value differs by ₹0.80","Accept within tolerance",CL)
case("S13","Metro Fleet Cabs","MFC/26/0907","2026-09-30",[(142000,18)],[E(P["sep"])],[K("2026-09-30",elig="Ineligible - 17(5)")],{P["sep"]:"Matched — blocked ITC"},"Employee cab hire (rent-a-cab): blocked u/s 17(5)(b)(i) unless a law requires the employer to provide it — no such evidence on file","Do not claim; review if a state night-shift transport rule applies",CL)
case("S14","Formosa Compute Co Ltd (Taiwan)","6377190","2026-09-09",[(1820000,18)],[E(P["sep"],sheet="IMPG",port="INBLR4",txb=[1905000])],[K("2026-09-09")],{P["sep"]:"Mismatch — import value"},"Bill of entry assessable value ₹19,05,000 (freight and insurance added) vs books ₹18,20,000","Claim IGST per bill of entry; correct books",CL)
# ---------------- OCT ----------------
exacts("O",P["oct"])
case("O11","Kaveri Printers","KP-0219","2026-02-17",[(26500,18)],[E(P["oct"])],[],{P["oct"]:"In 2B only — prior FY"},"FY 2025-26 (Feb-26) invoice reported in the Oct-26 GSTR-1 (filed 11-11-2026); booked in Feb-26 books. Oct-26 3B is due 20-11-2026, inside the 30-Nov-2026 limit","Claim in Oct-26 3B if not already claimed — last chance",CL)
case("O12","Festive Gifts & Hampers","FGH/26/1504","2026-10-28",[(185000,18)],[E(P["oct"])],[K("2026-10-28",elig="Ineligible - 17(5)")],{P["oct"]:"Matched — blocked ITC"},"Diwali gift hampers for clients and staff: blocked u/s 17(5)(h)","Do not claim",CL)
case("O13","Lumen Analytics Inc (USA)","LA-2026-1004","2026-10-02",[(640000,18)],[],[K("2026-10-02",rcm="Y")],{P["oct"]:IMPSVC},"Quarterly SaaS import of services, correctly booked under reverse charge","Pay IGST in 3.1(d); claim in 4(A)(2)",CL)
case("O14","TalentBridge HR Services","TB/26/0688","2026-10-30",[(198000,18)],[E(P["nov"])],[K("2026-10-30")],{P["oct"]:"In books only",P["nov"]:"In 2B only — matches Oct books"},"Supplier reported the Oct invoice in its Nov GSTR-1","Oct: hold. Nov: claim","Closed in Nov — matched across periods")
# ---------------- NOV ----------------
exacts("N",P["nov"])
case("N11","Apex Telecom Ltd","ATL/2603/104411","2026-03-05",[(31000,18)],[E(P["nov"],itc="No",reason="Return filed post annual cut-off")],[],{P["nov"]:"In 2B only — ITC not available"},"FY 2025-26 (Mar-26) invoice reported in the Nov-26 GSTR-1 (filed 11-12-2026), after the 30-Nov-2026 time limit u/s 16(4)","No ITC; report in 4(D)(2). Was booked in Mar-26: reverse any ITC taken then",CL)
case("N12","Urban Interiors & Works","UIW/26/0211","2026-11-16",[(1450000,18)],[E(P["nov"])],[K("2026-11-16",elig="Ineligible - 17(5)")],{P["nov"]:"Matched — blocked ITC"},"Fit-out of the new office floor, capitalised as leasehold improvements: blocked u/s 17(5)(c)/(d)","Do not claim; add GST to asset cost",CL)
case("N13","Helix Laptops & Systems","HLS/26-27/0802","2026-11-20",[(560000,18)],[E(P["nov"])],[K("2026-11-20",elig="Ineligible - 17(5)")],{P["nov"]:"Matched — blocked ITC"},"20 laptops bought for a school under the CSR programme: blocked u/s 17(5)(fa)","Do not claim",CL)
case("N14","PowerGrid UPS Services","PUS/0644","2026-11-09",[(38500,18)],[E(P["nov"])],[K("2026-11-09"),K("2026-11-10")],{P["nov"]:"Duplicate in books"},"UPS AMC invoice booked twice","Reverse one voucher","Open — reverse duplicate")
case("N15","ByteWorks Software Distributors","BWSD/20577","2026-11-28",[(352000,18)],[E(P["nov"])],[],{P["nov"]:"In 2B only — timing"},"Licence invoice received 03-12-2026; will be booked in Dec","Claim in Nov only if received by 30-Nov; else Dec","Open — booked in Dec")
case("N16","Stratus Data Centres Pvt Ltd","SDC/INV/09422","2026-11-30",[(256000,18)],[],[K("2026-11-30")],{P["nov"]:"In books only"},"Month-end invoice; supplier will report it in its Dec GSTR-1","Hold; claim in Dec","Open — expected in Dec 2B")
case("N17","Annapurna Snacks & Pantry","ASP/26/0391","2026-11-12",[(14800,5)],[],[K("2026-11-12",comp=True)],{P["nov"]:"In books only — ITC not allowed"},"Pantry supplies from a composition supplier (bill of supply); books took CGST/SGST","Reverse ITC; expense it","Open — reverse in books")
