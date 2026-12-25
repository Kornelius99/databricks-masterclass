"""Diagrams for the Azure DE course (PIL). Drawn illustrations, not portal screenshots."""
import os, math
from PIL import Image, ImageDraw, ImageFont
OUT = "/home/user/py-courses/azure_de/work/pics"; os.makedirs(OUT, exist_ok=True)
W, H = 1760, 830
BG=(24,30,46); BOX=(36,45,68); LINE=(90,104,135); FG=(236,240,248); MUTED=(150,162,186)
AZ=(0,120,212); AZL=(80,170,240); GREEN=(74,222,128); RED=(248,113,113); YELLOW=(250,204,21); ORANGE=(240,140,40); PURPLE=(167,139,250)
F="/usr/share/fonts/opentype/inter/Inter-Regular.otf"; FB="/usr/share/fonts/opentype/inter/Inter-Bold.otf"
def f(s,b=False): return ImageFont.truetype(FB if b else F, s)
def canvas(): im=Image.new("RGB",(W,H),BG); return im, ImageDraw.Draw(im)
def box(d,xy,label=None,fill=BOX,outline=None,size=28,color=FG,sub=None,subsize=20):
    d.rounded_rectangle(xy,14,fill=fill,outline=outline,width=3 if outline else 0)
    cx,cy=(xy[0]+xy[2])//2,(xy[1]+xy[3])//2
    if label: d.text((cx,cy-(13 if sub else 0)),label,font=f(size,True),fill=color,anchor="mm")
    if sub: d.text((cx,cy+20),sub,font=f(subsize),fill=(MUTED if fill==BOX else (235,235,235)),anchor="mm")
def arrow(d,a,b,color=LINE,w=4):
    d.line([a,b],fill=color,width=w); g=math.atan2(b[1]-a[1],b[0]-a[0])
    d.polygon([b,(b[0]-18*math.cos(g-.4),b[1]-18*math.sin(g-.4)),(b[0]-18*math.cos(g+.4),b[1]-18*math.sin(g+.4))],fill=color)
def caption(d,t,c=YELLOW): d.text((W//2,H-36),t,font=f(30,True),fill=c,anchor="mm")
def save(im,n): p=os.path.join(OUT,n+".png"); im.save(p); return p

def hierarchy():
    im,d=canvas()
    levels=[("Tenant (Microsoft Entra ID)","who you are: users, groups, service principals",AZ),
            ("Management group","policies for many subscriptions (optional)",(60,90,140)),
            ("Subscription","the billing + quota boundary: sub-rideflow-prod",(60,90,140)),
            ("Resource group","a folder for things that live and die together: rg-rideflow-data-prod",(60,90,140))]
    y=40
    for i,(a,b,c) in enumerate(levels):
        x0=80+i*60; box(d,[x0,y,x0+1000,y+92],a,fill=c,size=30,sub=b)
        if i: arrow(d,(x0-30,y-28),(x0-30,y+46))
        y+=122
    res=[("ADLS Gen2","stlake…"),("Data Factory","adf-…"),("Databricks","dbw-…"),("Key Vault","kv-…"),("Event Hubs","evh-…")]
    for i,(a,b) in enumerate(res):
        x0=320+i*275; box(d,[x0,y+10,x0+250,y+110],a,outline=AZL,size=26,sub=b)
    d.text((1140,90),"Permissions (RBAC) can be",font=f(26,True),fill=YELLOW)
    d.text((1140,126),"given at ANY level and",font=f(26,True),fill=YELLOW)
    d.text((1140,162),"flow DOWN to everything below.",font=f(26,True),fill=YELLOW)
    caption(d,"Tenant → (management group) → subscription → resource group → resource")
    return save(im,"hierarchy")

def service_map():
    im,d=canvas()
    cols=[("INGEST",ORANGE,["Data Factory","Event Hubs","IoT Hub","Fabric Data Factory"]),
          ("STORE",AZL,["ADLS Gen2","Delta / Parquet","OneLake (Fabric)"]),
          ("PROCESS",GREEN,["Azure Databricks","Synapse Spark","Stream Analytics","Fabric Spark"]),
          ("SERVE",PURPLE,["Databricks SQL","Synapse SQL","Azure SQL","Power BI"]),
          ("GOVERN + OPERATE",YELLOW,["Entra ID + RBAC","Key Vault","Unity Catalog / Purview","Monitor + Log Analytics","GitHub / Azure DevOps"])]
    cw=330
    for i,(h,c,items) in enumerate(cols):
        x0=40+i*(cw+11)
        d.rounded_rectangle([x0,30,x0+cw,95],12,fill=c); d.text((x0+cw//2,62),h,font=f(28,True),fill=BG,anchor="mm")
        for j,it in enumerate(items):
            box(d,[x0,115+j*118,x0+cw,215+j*118],it,size=26)
    caption(d,"Bold choices this course uses: ADF · ADLS Gen2 · Databricks · Databricks SQL / Power BI · Unity Catalog")
    return save(im,"service_map")

def reference_arch():
    im,d=canvas()
    src=[("On-prem SQL Server","trips, drivers"),("Payments REST API","JSON, paginated"),("Ride events","GPS + status stream")]
    for i,(a,b) in enumerate(src): box(d,[30,70+i*200,330,190+i*200],a,size=24,sub=b)
    box(d,[420,80,690,180],"Data Factory",fill=(120,70,20),size=26,sub="+ self-hosted IR")
    box(d,[420,480,690,580],"Event Hubs",fill=(120,70,20),size=26,sub="Kafka endpoint")
    arrow(d,(330,130),(420,130)); arrow(d,(330,330),(420,160)); arrow(d,(330,530),(420,530))
    d.rounded_rectangle([780,40,1420,640],18,outline=AZL,width=3)
    d.text((1100,70),"ADLS Gen2  +  Azure Databricks (Unity Catalog)",font=f(24,True),fill=AZL,anchor="mm")
    for i,(a,b,c) in enumerate([("BRONZE","raw, as it arrived",(150,95,50)),("SILVER","clean, deduped, typed",(120,130,150)),("GOLD","star schema, KPIs",(170,140,30))]):
        box(d,[820,120+i*170,1380,240+i*170],a,fill=c,size=32,sub=b)
        if i: arrow(d,(1100,240+(i-1)*170),(1100,120+i*170))
    arrow(d,(690,130),(820,180)); arrow(d,(690,530),(820,200))
    box(d,[1500,170,1730,280],"Databricks SQL",size=24,sub="ad-hoc + BI")
    box(d,[1500,360,1730,470],"Power BI",size=26,sub="dashboards")
    arrow(d,(1380,520),(1500,225)); arrow(d,(1380,520),(1500,415))
    for i,t in enumerate(["Entra ID","Key Vault","Monitor","GitHub Actions"]):
        box(d,[420+i*330,680,720+i*330,750],t,fill=(70,62,20),size=24)
    caption(d,"RideFlow on Azure: the architecture we build in Part 1 and run in Part 2")
    return save(im,"reference_arch")

def portal_path(title,steps,tip,name,url="portal.azure.com"):
    im,d=canvas()
    d.rounded_rectangle([40,30,W-40,100],12,fill=(14,20,34))
    d.text((70,65),url,font=f(24),fill=MUTED,anchor="lm")
    d.text((W-70,65),"ILLUSTRATION · click path",font=f(22,True),fill=YELLOW,anchor="rm")
    d.text((60,130),title,font=f(36,True),fill=FG)
    y=200
    for i,(a,b) in enumerate(steps):
        d.ellipse([60,y,110,y+50],fill=AZ); d.text((85,y+25),str(i+1),font=f(26,True),fill=FG,anchor="mm")
        d.text((135,y+4),a,font=f(30,True),fill=FG); d.text((135,y+40),b,font=f(22),fill=MUTED)
        y+=88
    d.rounded_rectangle([60,H-120,W-60,H-50],12,fill=(70,62,20))
    d.text((90,H-85),tip,font=f(26,True),fill=YELLOW,anchor="lm")
    return save(im,name)

def environments():
    im,d=canvas()
    envs=[("DEV","sub-rideflow-dev","everyone builds + breaks things",GREEN),("TEST","sub-rideflow-test","automated tests, prod-like data shape",YELLOW),("PROD","sub-rideflow-prod","only pipelines deploy; humans read",RED)]
    for i,(a,b,c,col) in enumerate(envs):
        x0=60+i*570
        d.rounded_rectangle([x0,60,x0+520,520],18,outline=col,width=4)
        d.text((x0+260,110),a,font=f(48,True),fill=col,anchor="mm")
        d.text((x0+260,170),b,font=f(24),fill=MUTED,anchor="mm")
        for j,r in enumerate(["rg-rideflow-data-"+a.lower(),"stlakerideflow"+a.lower(),"adf-rideflow-"+a.lower(),"dbw-rideflow-"+a.lower(),"kv-rideflow-"+a.lower()]):
            d.text((x0+40,220+j*55),r,font=f(26),fill=FG)
        d.text((x0+260,490),c,font=f(22),fill=MUTED,anchor="mm")
        if i: arrow(d,(x0-50,300),(x0-5,300),color=AZL,w=6)
    d.text((W//2,600),"code moves left → right through Git + CI/CD.   Data never moves from prod back to dev unmasked.",font=f(28,True),fill=FG,anchor="mm")
    caption(d,"Same names, different suffix: one pattern for every resource")
    return save(im,"environments")

# ---------------- Module 2: the data lake ----------------
def blob_vs_hns():
    im,d=canvas()
    for k,(title,col,lines,res) in enumerate([
        ("Flat namespace (plain Blob)",RED,["container: bronze","  trips/2026-12-01/part-0001.parquet","  trips/2026-12-01/part-0002.parquet","  … 40,000 more files","'folders' are only a / in the name"],
         "Rename trips/ → trips_v1/  =  copy + delete EVERY file"),
        ("Hierarchical namespace (ADLS Gen2)",GREEN,["filesystem: bronze","  [dir] trips/","     [dir] 2026-12-01/","        part-0001.parquet …","real directories with their own ACLs"],
         "Rename trips/ → trips_v1/  =  ONE metadata operation")]):
        x0=60+k*840
        d.rounded_rectangle([x0,40,x0+800,600],18,outline=col,width=4)
        d.text((x0+400,90),title,font=f(32,True),fill=col,anchor="mm")
        for j,l in enumerate(lines): d.text((x0+40,160+j*62),l,font=f(28,j==0),fill=FG if j<4 else MUTED)
        d.rounded_rectangle([x0+30,480,x0+770,570],12,fill=(60,30,30) if k==0 else (25,60,40))
        d.text((x0+400,525),res,font=f(25,True),fill=col,anchor="mm")
    d.text((W//2,660),"Spark and Delta rename and list directories constantly → HNS makes jobs faster and commits safer",font=f(28,True),fill=FG,anchor="mm")
    caption(d,"Same storage account type, one checkbox at creation time: 'Enable hierarchical namespace'")
    return save(im,"blob_vs_hns")

def lake_zones():
    im,d=canvas()
    z=[("landing","as received","ADF / Event Hubs","CSV, JSON",(110,80,50)),
       ("bronze","append-only history","ingest jobs","Delta",(150,95,50)),
       ("silver","clean · deduped · typed","transform jobs","Delta",(120,130,150)),
       ("gold","facts · dims · KPIs","modelling jobs","Delta",(170,140,30))]
    X0=330; CW=355
    for i,(a,b,w,fmt,c) in enumerate(z):
        x0=X0+i*CW
        box(d,[x0,50,x0+CW-25,190],a.upper(),fill=c,size=38,sub=b,subsize=21)
        if i: arrow(d,(x0-25,120),(x0,120),color=AZL)
    rows=[("Written by",)+tuple(x[2] for x in z),("Format",)+tuple(x[3] for x in z),
          ("Who can WRITE","ingest identity","ingest identity","transform identity","modelling identity"),
          ("Who can READ","ingest jobs","engineers","engineers, DS","analysts, Power BI"),
          ("Retention","30-90 days","years (replay)","years","while used"),
          ("Tier","hot → cool → archive","hot / cool","hot","hot")]
    for r,row in enumerate(rows):
        y=215+r*72
        d.text((60,y+36),row[0],font=f(25,True),fill=YELLOW,anchor="lm")
        for i,v in enumerate(row[1:]): d.text((X0+i*CW+(CW-25)//2,y+36),v,font=f(24),fill=FG,anchor="mm")
        d.line([(50,y+70),(W-50,y+70)],fill=(50,60,85),width=2)
    caption(d,"One container per zone → permissions, retention and cost are set per zone, not per file")
    return save(im,"lake_zones")

def tiers():
    im,d=canvas()
    t=[("HOT","read often","highest storage $\nlowest read $","none",GREEN),("COOL","read monthly","lower storage $\nhigher read $","30 days",AZL),
       ("COLD","read rarely","lower again","90 days",PURPLE),("ARCHIVE","almost never","lowest storage $\nhours to read back","180 days",ORANGE)]
    for i,(a,b,c,m,col) in enumerate(t):
        x0=60+i*420
        d.rounded_rectangle([x0,50,x0+380,520],18,outline=col,width=4)
        d.text((x0+190,110),a,font=f(48,True),fill=col,anchor="mm")
        d.text((x0+190,175),b,font=f(28),fill=FG,anchor="mm")
        d.multiline_text((x0+190,270),c,font=f(26),fill=MUTED,anchor="mm",align="center",spacing=10)
        d.text((x0+190,390),"min. stay",font=f(22),fill=MUTED,anchor="mm")
        d.text((x0+190,430),m,font=f(34,True),fill=FG,anchor="mm")
        if i: arrow(d,(x0-35,285),(x0,285),color=col)
    d.text((W//2,600),"Leave a blob early → you pay the rest of the minimum stay (early deletion charge)",font=f(30,True),fill=FG,anchor="mm")
    d.text((W//2,660),"Archive is OFFLINE: rehydrate first (standard: up to ~15 h; high priority: faster, costs more)",font=f(28),fill=MUTED,anchor="mm")
    caption(d,"Prices change and differ by region: check the Azure pricing page. The SHAPE of the trade-off doesn't change.")
    return save(im,"tiers")

# ---------------- Module 3: identity & access ----------------
def identities():
    im,d=canvas()
    d.rounded_rectangle([40,30,W-40,110],14,fill=AZ); d.text((W//2,70),"Microsoft Entra ID (the tenant): every caller is an identity",font=f(32,True),fill=FG,anchor="mm")
    cols=[("User","a person","you, in the portal or VS Code","MFA, leaves the company",AZL),
          ("Group","many users","data-engineers, analysts-finance","grant roles to GROUPS, not people",PURPLE),
          ("Service principal","an app's identity","CI/CD, external tools","has a SECRET or CERT you must rotate",ORANGE),
          ("Managed identity","an Azure resource's identity","ADF, Databricks access connector, Functions","NO secret: Azure handles it",GREEN)]
    for i,(a,b,c,e,col) in enumerate(cols):
        x0=50+i*420
        d.rounded_rectangle([x0,150,x0+390,640],18,outline=col,width=4)
        d.text((x0+195,205),a,font=f(32,True),fill=col,anchor="mm")
        d.text((x0+195,255),b,font=f(24),fill=FG,anchor="mm")
        y=330
        for ln in [c[i_:i_+30] for i_ in range(0,len(c),30)] if False else _wrapw(d,c,24,350):
            d.text((x0+195,y),ln,font=f(24),fill=MUTED,anchor="mm"); y+=34
        y=520
        for ln in _wrapw(d,e,24,350):
            d.text((x0+195,y),ln,font=f(24,True),fill=FG,anchor="mm"); y+=34
    caption(d,"Pipelines should run as MANAGED IDENTITIES. Humans get access through GROUPS.")
    return save(im,"identities")

def _wrapw(d,text,size,maxw,bold=False):
    out=[]; cur=""
    for w_ in text.split():
        t_=(cur+" "+w_).strip()
        if d.textlength(t_,font=f(size,bold))>maxw and cur: out.append(cur); cur=w_
        else: cur=t_
    if cur: out.append(cur)
    return out

def planes():
    im,d=canvas()
    for k,(t,sub,col,roles,ex) in enumerate([
        ("CONTROL plane","manage the RESOURCE  ·  management.azure.com",ORANGE,["Owner","Contributor","Reader","Storage Account Contributor"],"create the account, change networking, read keys*"),
        ("DATA plane","read/write the DATA  ·  <account>.dfs.core.windows.net",GREEN,["Storage Blob Data Owner","Storage Blob Data Contributor","Storage Blob Data Reader","+ ACLs on directories/files"],"list, read, write, delete files")]):
        x0=60+k*840
        d.rounded_rectangle([x0,40,x0+800,560],18,outline=col,width=4)
        d.text((x0+400,95),t,font=f(40,True),fill=col,anchor="mm")
        d.text((x0+400,145),sub,font=f(22),fill=MUTED,anchor="mm")
        for j,r in enumerate(roles): box(d,[x0+60,190+j*78,x0+740,250+j*78],r,size=26)
        d.text((x0+400,520),ex,font=f(24,True),fill=FG,anchor="mm")
    d.rounded_rectangle([60,590,W-60,700],14,fill=(70,30,30))
    d.text((W//2,625),"Owner / Contributor on the account does NOT let you read files through Entra ID",font=f(30,True),fill=RED,anchor="mm")
    d.text((W//2,670),"* …but Contributor can read the ACCOUNT KEYS, which unlock everything. That's why keys get disabled.",font=f(24),fill=FG,anchor="mm")
    caption(d,"The #1 cause of '403 AuthorizationPermissionMismatch': a control-plane role, no data-plane role")
    return save(im,"planes")

def tree403():
    im,d=canvas()
    d.text((W//2,40),"Got a 403 from storage? Read the ERROR CODE first.",font=f(34,True),fill=YELLOW,anchor="mm")
    br=[("AuthorizationPermissionMismatch","identity is known, lacks permission",["Data-plane role at the right scope?","Role just assigned? wait (propagation delay)","ACL: execute (x) on EVERY parent dir?","Right identity? (dev MI vs prod MI)"],RED),
        ("AuthorizationFailure","request blocked before permissions",["Storage firewall / 'public access disabled'?","Private endpoint + DNS resolves privately?","Trusted services / resource instance rule?","Running from an allowed VNet / IP?"],ORANGE),
        ("AuthenticationFailed","who are you? signature/token bad",["SAS expired or clock skew?","Account key rotated / wrong key?","Token for the wrong tenant/resource?","Shared key access disabled on account?"],PURPLE)]
    for i,(code,mean,checks,col) in enumerate(br):
        x0=40+i*565
        d.rounded_rectangle([x0,90,x0+540,190],14,fill=col)
        d.text((x0+270,125),code,font=f(25,True),fill=BG,anchor="mm")
        d.text((x0+270,163),mean,font=f(21),fill=BG,anchor="mm")
        for j,c in enumerate(checks):
            box(d,[x0,215+j*110,x0+540,305+j*110],None)
            d.text((x0+25,260+j*110),f"{j+1}. {c}",font=f(23,True),fill=FG,anchor="lm")
    caption(d,"Permissions problem, network problem, or credential problem: the code tells you which")
    return save(im,"tree403")

def rideflow_access():
    im,d=canvas()
    ids=["ADF managed identity","Databricks access connector","CI/CD (GitHub OIDC)","grp-data-engineers","grp-analysts"]
    zones=["landing","bronze","silver","gold","Key Vault"]
    cell={(0,0):"write",(0,4):"get secrets",(1,0):"read",(1,1):"write",(1,2):"write",(1,3):"write",(1,4):"—",
          (2,4):"—",(3,0):"read",(3,1):"read",(3,2):"read",(3,3):"read",(4,3):"read (via UC)"}
    X0=480; CW=250
    for j,z in enumerate(zones): d.text((X0+j*CW+CW//2,60),z,font=f(28,True),fill=AZL,anchor="mm")
    for i,idn in enumerate(ids):
        y=110+i*100
        d.text((60,y+40),idn,font=f(26,True),fill=FG,anchor="lm")
        for j in range(len(zones)):
            v=cell.get((i,j),"")
            if i==2 and j<4: v="deploy only"
            col={"write":ORANGE,"read":GREEN,"get secrets":PURPLE,"deploy only":MUTED}.get(v.split(" (")[0],GREEN if v else BOX)
            d.rounded_rectangle([X0+j*CW+10,y,X0+j*CW+CW-10,y+80],12,fill=BOX if not v or v=="—" else (40,52,78),outline=col if v and v!="—" else None,width=3)
            d.text((X0+j*CW+CW//2,y+40),v or "no access",font=f(22,bool(v)),fill=col if v and v!="—" else (95,105,130),anchor="mm")
    caption(d,"RideFlow least-privilege matrix: every row is a reason, every blank is on purpose")
    return save(im,"rideflow_access")

# ---------------- Module 4: ADF ----------------
def adf_blocks():
    im,d=canvas()
    box(d,[60,60,420,190],"Linked service",fill=(70,62,20),size=32,sub="HOW to connect (server, auth)")
    box(d,[520,60,880,190],"Dataset",fill=(40,70,110),size=32,sub="WHAT data (table, folder, format)")
    box(d,[980,60,1340,190],"Activity",fill=(30,90,60),size=32,sub="DO something (Copy, Lookup…)")
    box(d,[1420,60,1720,190],"Trigger",fill=(110,50,60),size=32,sub="WHEN to run")
    arrow(d,(420,125),(520,125)); arrow(d,(880,125),(980,125))
    d.rounded_rectangle([940,240,1740,520],18,outline=GREEN,width=4)
    d.text((1340,275),"PIPELINE = activities + dependencies + parameters",font=f(26,True),fill=GREEN,anchor="mm")
    for i,(a,c) in enumerate([("Lookup",AZL),("ForEach",PURPLE),("Copy",GREEN),("Notebook",ORANGE)]):
        box(d,[970+i*190,320,1130+i*190,410],a,outline=c,size=26)
        if i: arrow(d,(970+i*190-30,365),(970+i*190,365))
    d.text((1340,470),"on success / on failure / on completion / on skip",font=f(22),fill=MUTED,anchor="mm")
    arrow(d,(1570,190),(1570,240))
    d.rounded_rectangle([60,580,W-60,720],18,fill=(28,36,56),outline=AZL,width=3)
    d.text((W//2,615),"INTEGRATION RUNTIME: the compute that actually moves the data",font=f(28,True),fill=AZL,anchor="mm")
    d.text((W//2,665),"Azure IR (cloud → cloud)   ·   Self-hosted IR (on-prem / private network)   ·   Managed VNet IR (private endpoints)",font=f(24),fill=FG,anchor="mm")
    d.multiline_text((60,250),"A linked service is like a\nconnection string.\nA dataset is a pointer to\ndata through it.\nAn activity uses datasets.",font=f(28),fill=MUTED,spacing=12)
    caption(d,"Every ADF object is a JSON file: that's what goes into Git and CI/CD")
    return save(im,"adf_blocks")

def adf_triggers():
    im,d=canvas()
    rows=[("Schedule","every day 02:00","fire-and-forget; no memory of past runs","daily batch",AZL),
          ("Tumbling window","fixed windows 00:00-01:00, 01:00-02:00 …","each window runs once; BACKFILL; retries; depends on other windows","incremental + backfills",GREEN),
          ("Storage event","a blob is created in landing/","runs per file; reacts in ~minutes","file drops from partners",ORANGE),
          ("Custom event","Event Grid topic message","decoupled: another system says 'ready'","upstream signals",PURPLE)]
    for i,(a,b,c,u,col) in enumerate(rows):
        y=40+i*170
        d.rounded_rectangle([50,y,420,y+140],16,fill=col); d.text((235,y+70),a,font=f(32,True),fill=BG,anchor="mm")
        d.text((460,y+30),b,font=f(28,True),fill=FG); d.text((460,y+75),c,font=f(24),fill=MUTED)
        d.text((W-60,y+70),"use for: "+u,font=f(24,True),fill=col,anchor="rm")
    caption(d,"Backfill or 'process each hour exactly once' → tumbling window. Simple daily job → schedule.")
    return save(im,"adf_triggers")

# ---------------- Module 5 ----------------
def metadata_pattern():
    im,d=canvas()
    d.rounded_rectangle([40,40,560,560],18,outline=YELLOW,width=4)
    d.text((300,80),"control table (Azure SQL)",font=f(28,True),fill=YELLOW,anchor="mm")
    rows=[("table","load","watermark"),("trips","incremental","12-15 00:45"),("drivers","full","-"),("riders","full","-"),("cities","full","-"),("promo_codes","(disabled)","-")]
    for i,r in enumerate(rows):
        for j,v in enumerate(r): d.text((70+j*165,130+i*62),v,font=f(24,i==0),fill=FG if i else MUTED)
    box(d,[660,70,960,170],"Lookup",outline=AZL,size=30,sub="read enabled rows")
    box(d,[660,250,960,350],"ForEach",outline=PURPLE,size=30,sub="batchCount = 4")
    arrow(d,(560,120),(660,120)); arrow(d,(810,170),(810,250))
    d.rounded_rectangle([1040,40,1730,560],18,outline=GREEN,width=4)
    d.text((1385,80),"inside ForEach (one table)",font=f(26,True),fill=GREEN,anchor="mm")
    for i,(a,b) in enumerate([("If load = incremental","Lookup new max(watermark)"),("Copy","query built from @item() + watermark"),("Stored procedure","UPDATE last_watermark  (only on success)"),("On failure","log row + alert, keep going")]):
        box(d,[1080,120+i*105,1690,205+i*105],a,size=26,sub=b)
    arrow(d,(960,300),(1040,300))
    d.text((W//2,640),"Add a table = add a ROW, not a pipeline.  300 tables, 1 pipeline, 1 place to fix bugs.",font=f(32,True),fill=FG,anchor="mm")
    caption(d,"Metadata-driven ingestion: the pattern almost every Azure team ends up with")
    return save(im,"metadata_pattern")

def watermark_timeline():
    im,d=canvas()
    y=250; d.line([(80,y),(W-80,y)],fill=LINE,width=6)
    marks=[(200,"run 1","max = 00:45",AZL),(900,"run 2","max = 08:20",AZL),(1500,"run 3","?",YELLOW)]
    for x,a,b,c in marks:
        d.line([(x,y-40),(x,y+40)],fill=c,width=6); d.text((x,y-70),a,font=f(30,True),fill=c,anchor="mm"); d.text((x,y+75),b,font=f(26),fill=FG,anchor="mm")
    d.rounded_rectangle([210,y-22,890,y+22],10,fill=(40,80,60)); d.text((550,y),"run 2 copies:  00:45 < updated_at <= 08:20",font=f(22,True),fill=FG,anchor="mm")
    d.ellipse([835,y-110,865,y-80],fill=RED)
    d.text((850,y-140),"row committed LATE with updated_at = 08:15",font=f(24,True),fill=RED,anchor="mm")
    lines=["Long transactions, clock skew, or batch jobs write timestamps that are ALREADY behind the watermark.",
           "Run 3 asks for  > 08:20  →  the 08:15 row is never copied. No error. Silent data loss.",
           "Fix: lookback window ( > watermark − 30 min ) + dedup on the key in bronze  →  overlap is harmless."]
    for i,l in enumerate(lines): d.text((80,450+i*60),l,font=f(28,i==2),fill=[FG,RED,GREEN][i])
    caption(d,"The watermark trap: the most common silent bug in incremental loads")
    return save(im,"watermark_timeline")

def trycatch():
    im,d=canvas()
    for k,(t,col,res) in enumerate([("Try-catch, the trap",RED,"pipeline status: SUCCEEDED  (copy failed!)"),("Try-catch, done right",GREEN,"pipeline status: FAILED  (alert fires, rerun works)")]):
        x0=60+k*840
        d.rounded_rectangle([x0,40,x0+800,600],18,outline=col,width=4)
        d.text((x0+400,85),t,font=f(34,True),fill=col,anchor="mm")
        box(d,[x0+250,140,x0+550,230],"Copy",outline=AZL,size=30,sub="FAILS")
        arrow(d,(x0+400,230),(x0+400,300),color=RED); d.text((x0+420,265),"on failure",font=f(22),fill=RED)
        box(d,[x0+200,300,x0+600,390],"Log error to table",outline=ORANGE,size=26,sub="succeeds")
        if k==1:
            arrow(d,(x0+400,390),(x0+400,440),color=GREEN)
            box(d,[x0+250,440,x0+550,520],"Fail activity",fill=(110,40,40),size=28,sub="re-raise the error")
        d.text((x0+400,570),res,font=f(26,True),fill=col,anchor="mm")
    d.text((W//2,660),"ADF judges a run by its LEAF activities: a handled failure counts as success. Handle it, then fail on purpose.",font=f(27,True),fill=FG,anchor="mm")
    caption(d,"Error handling that keeps alerts honest")
    return save(im,"trycatch")

# ---------------- Module 6: connections ----------------
def shir():
    im,d=canvas()
    d.rounded_rectangle([40,60,760,640],20,outline=ORANGE,width=4); d.text((400,95),"RideFlow data centre (on-prem)",font=f(28,True),fill=ORANGE,anchor="mm")
    box(d,[80,150,360,260],"SQL Server",size=28,sub="sql-ops-01 : 1433")
    box(d,[80,300,360,410],"File share",size=28,sub="\\\\files01\\exports")
    box(d,[80,450,360,560],"Oracle",size=28,sub="ora-fin : 1521")
    d.rounded_rectangle([430,220,730,500],16,fill=(60,45,20),outline=YELLOW,width=3)
    d.text((580,265),"Self-hosted IR",font=f(28,True),fill=YELLOW,anchor="mm")
    for i,t in enumerate(["node 1 (VM)","node 2 (VM)  HA"]): box(d,[460,300+i*90,700,370+i*90],t,size=22)
    for y in (205,355,505): arrow(d,(360,y),(430,360))
    d.text((580,560),"Windows · JRE for Parquet/ORC",font=f(20),fill=MUTED,anchor="mm")
    d.rounded_rectangle([960,60,1720,640],20,outline=AZL,width=4); d.text((1340,95),"Azure",font=f(28,True),fill=AZL,anchor="mm")
    box(d,[1040,170,1640,270],"Data Factory service",size=28,sub="sends jobs, receives status")
    box(d,[1040,420,1640,520],"ADLS Gen2 (landing)",size=28,sub="data goes straight here")
    arrow(d,(730,320),(1040,220),color=GREEN,w=5); arrow(d,(730,420),(1040,470),color=GREEN,w=5)
    d.text((850,215),"OUTBOUND 443",font=f(24,True),fill=GREEN,anchor="mm"); d.text((850,520),"OUTBOUND 443",font=f(24,True),fill=GREEN,anchor="mm")
    d.text((880,365),"no inbound ports",font=f(24,True),fill=RED,anchor="mm")
    caption(d,"The IR pulls work from Azure and pushes data out: firewall needs outbound HTTPS only")
    return save(im,"shir")

def private_dns():
    im,d=canvas()
    for k,(t,col,steps,res) in enumerate([
        ("Without private DNS",RED,["stlakerideflowprod.dfs.core.windows.net","→ CNAME …privatelink.dfs.core.windows.net","→ PUBLIC IP 20.x.x.x"],"public access disabled → 403 AuthorizationFailure"),
        ("With private DNS zone linked",GREEN,["stlakerideflowprod.dfs.core.windows.net","→ CNAME …privatelink.dfs.core.windows.net","→ PRIVATE IP 10.20.1.5 (private endpoint)"],"traffic stays on the VNet → works")]):
        x0=60+k*840
        d.rounded_rectangle([x0,50,x0+800,560],18,outline=col,width=4)
        d.text((x0+400,100),t,font=f(34,True),fill=col,anchor="mm")
        for j,s_ in enumerate(steps): d.text((x0+40,190+j*80),s_,font=f(26,j==2),fill=FG if j<2 else col)
        d.text((x0+40,460),res,font=f(26,True),fill=col)
    d.text((W//2,630),"Check from the CALLER's machine:  nslookup stlakerideflowprod.dfs.core.windows.net  →  must be 10.x",font=f(30,True),fill=YELLOW,anchor="mm")
    caption(d,"Private endpoint created but DNS not linked = the #1 private networking mistake")
    return save(im,"private_dns")

def conn_layers():
    im,d=canvas()
    L=[("1  DNS","does the name resolve, to the RIGHT ip?","nslookup / Resolve-DnsName","wrong DNS server · private zone not linked",AZL),
       ("2  TCP","can we reach ip:port?","Test-NetConnection -Port 1433","refused = nothing listening · timeout = firewall/NSG/route",GREEN),
       ("3  TLS","does the handshake work?","openssl s_client / driver log","TLS 1.2 only · cert chain · hostname mismatch",PURPLE),
       ("4  AUTH","are the credentials accepted?","error code from the source","wrong password · expired secret · no login rights",ORANGE),
       ("5  QUERY","does the user see the object?","run the SQL yourself","no SELECT permission · wrong schema · timeout",YELLOW)]
    for i,(a,b,c,e,col) in enumerate(L):
        y=30+i*130
        d.rounded_rectangle([50,y,330,y+110],14,fill=col); d.text((190,y+55),a,font=f(34,True),fill=BG,anchor="mm")
        d.text((370,y+18),b,font=f(28,True),fill=FG); d.text((370,y+62),"test: "+c,font=f(23),fill=MUTED)
        d.text((W-60,y+55),e,font=f(23,True),fill=col,anchor="rm")
    caption(d,"Debug connections bottom-up. Each layer has ONE test. Don't touch passwords until DNS + TCP pass.")
    return save(im,"conn_layers")

# ---------------- Module 7: Databricks + Unity Catalog ----------------
def dbx_arch():
    im,d=canvas()
    d.rounded_rectangle([40,50,700,640],20,outline=PURPLE,width=4); d.text((370,90),"CONTROL plane (Databricks-managed)",font=f(28,True),fill=PURPLE,anchor="mm")
    for i,(a,b) in enumerate([("Workspace UI + APIs","notebooks, jobs, Git folders"),("Unity Catalog","metastore: names, grants, lineage"),("Jobs scheduler","Lakeflow Jobs / Workflows"),("Serverless compute","runs in Databricks' account")]):
        box(d,[80,140+i*120,660,240+i*120],a,size=28,sub=b)
    d.rounded_rectangle([800,50,1720,640],20,outline=AZL,width=4); d.text((1260,90),"YOUR Azure subscription",font=f(28,True),fill=AZL,anchor="mm")
    d.rounded_rectangle([840,140,1680,360],16,outline=GREEN,width=3); d.text((1260,170),"compute plane: your VNet (VNet injection)",font=f(24,True),fill=GREEN,anchor="mm")
    for i,t in enumerate(["cluster VMs","no public IPs (secure cluster connectivity)"]): box(d,[870,200+i*75,1650,260+i*75],t,size=24)
    box(d,[840,400,1240,520],"ADLS Gen2",size=30,sub="your data stays here")
    box(d,[1280,400,1680,520],"Access connector",size=28,sub="managed identity for UC")
    d.text((1260,580),"+ managed resource group (Databricks-owned, don't edit)",font=f(22),fill=MUTED,anchor="mm")
    arrow(d,(700,330),(840,250),color=FG); d.text((745,240),"commands",font=f(20),fill=MUTED,anchor="mm")
    caption(d,"Databricks runs the brains; your data and classic clusters live in YOUR subscription")
    return save(im,"dbx_arch")

def uc_hierarchy():
    im,d=canvas()
    box(d,[620,30,1140,120],"Metastore",fill=PURPLE,size=34,sub="one per region, attached to workspaces")
    cats=[("rideflow_dev",GREEN),("rideflow_prod",RED),("sandbox",YELLOW)]
    for i,(c,col) in enumerate(cats):
        x0=110+i*540; box(d,[x0,190,x0+460,280],"catalog: "+c,outline=col,size=28)
        arrow(d,(880,120),(x0+230,190),color=LINE,w=3)
    for j,s_ in enumerate(["bronze","silver","gold"]):
        x0=660+j*0; y=340+j*0
    schemas=["bronze","silver","gold"]
    for j,s_ in enumerate(schemas):
        x0=650+(j-1)*360; box(d,[x0-150,350,x0+150,430],"schema: "+s_,size=26)
        arrow(d,(880,280),(x0,350),color=LINE,w=3)
    objs=[("TABLE","managed / external"),("VIEW","incl. dynamic"),("VOLUME","raw files"),("FUNCTION","UDF, row filter"),("MODEL","ML models")]
    for k,(a,b) in enumerate(objs):
        x0=140+k*310; box(d,[x0,520,x0+280,620],a,outline=AZL,size=28,sub=b)
        arrow(d,(1010,430),(x0+140,520),color=LINE,w=2)
    d.text((W//2,680),"three-level names:  rideflow_prod.gold.fct_trips      grants inherit DOWN: catalog → schema → object",font=f(28,True),fill=YELLOW,anchor="mm")
    caption(d,"Unity Catalog: one place for names, permissions, lineage and audit across workspaces")
    return save(im,"uc_hierarchy")

def uc_storage():
    im,d=canvas()
    steps=[("Access connector","Azure resource with a MANAGED IDENTITY","Storage Blob Data Contributor on the lake",ORANGE),
           ("Storage credential","UC object that points at the connector","CREATE ... (UI or API)",PURPLE),
           ("External location","credential + a path (abfss://…)","GRANT READ FILES / CREATE TABLE",AZL),
           ("Catalog / schema / table","managed location or external table","users get TABLE grants only",GREEN)]
    for i,(a,b,c,col) in enumerate(steps):
        x0=40+i*430
        d.rounded_rectangle([x0,80,x0+400,420],18,outline=col,width=4)
        d.text((x0+200,130),a,font=f(28,True),fill=col,anchor="mm")
        for j,ln in enumerate(_wrapw(d,b,24,360)): d.text((x0+200,200+j*34),ln,font=f(24),fill=FG,anchor="mm")
        for j,ln in enumerate(_wrapw(d,c,22,360,True)): d.text((x0+200,330+j*32),ln,font=f(22,True),fill=MUTED,anchor="mm")
        if i: arrow(d,(x0-30,250),(x0,250),color=col,w=5)
    d.rounded_rectangle([60,480,W-60,620],16,fill=(25,60,40))
    d.text((W//2,520),"Users never get storage roles. Analysts get  SELECT on rideflow_prod.gold  and that's all.",font=f(30,True),fill=GREEN,anchor="mm")
    d.text((W//2,580),"Storage access is the connector's job → one identity to audit, not 200 people.",font=f(26),fill=FG,anchor="mm")
    caption(d,"How Unity Catalog reaches ADLS Gen2: identity → credential → location → tables")
    return save(im,"uc_storage")

# ---------------- Module 8: bronze ----------------
def bronze_flow():
    im,d=canvas()
    def panel(x0,x1,title,col,lines,lcol=FG,fill=None):
        d.rounded_rectangle([x0,120,x1,470],18,outline=col,width=4,fill=fill)
        d.text(((x0+x1)//2,165),title,font=f(30,True),fill=col,anchor="mm")
        for i,t in enumerate(lines): d.text((x0+25,225+i*46),t,font=f(23),fill=lcol)
    panel(30,370,"landing/",ORANGE,["from ADF copy:","ingest_date=12-01/","ingest_date=12-02/","… new files arrive"],MUTED)
    panel(440,1010,"Auto Loader (cloudFiles)",PURPLE,["• finds NEW files only","• tracks schema (schemaLocation)","• new cols → evolve / _rescued_data","• adds _metadata.file_path","• availableNow = batch-like"],FG,(40,30,70))
    panel(1080,1430,"bronze.trips",GREEN,["Delta, append-only","+ _source_file","+ _ingested_at","+ _rescued_data"],GREEN)
    panel(1500,1730,"checkpoint/",MUTED,["which files","are done"],MUTED)
    arrow(d,(370,295),(440,295),color=FG,w=5); arrow(d,(1010,295),(1080,295),color=FG,w=5)
    d.line([(725,470),(725,500),(1615,500),(1615,470)],fill=MUTED,width=2)
    d.rounded_rectangle([60,540,W-60,640],16,fill=(25,60,40))
    d.text((W//2,590),"Bronze = what the source sent, unchanged + where/when it came from. No cleaning here.",font=f(30,True),fill=GREEN,anchor="mm")
    caption(d,"Raw files in, append-only Delta out: rerunnable, traceable, nothing lost")
    return save(im,"bronze_flow")

def schema_modes():
    im,d=canvas()
    rows=[("addNewColumns (default)","stream STOPS once with a new-column error, schema updated,\nnext start includes it: use with job retries",GREEN),
          ("rescue","schema never changes; unknown columns go into _rescued_data (JSON)\n→ nothing lost, you decide later",AZL),
          ("failOnNewColumns","stops and stays stopped until someone changes the schema\n→ for strict contracts",ORANGE),
          ("none","new columns ignored (and NOT rescued unless you ask)\n→ how data goes missing silently",RED)]
    for i,(a,b,col) in enumerate(rows):
        y=40+i*150
        d.rounded_rectangle([50,y,560,y+125],14,fill=col); d.text((305,y+62),a,font=f(30,True),fill=BG,anchor="mm")
        for j,ln in enumerate(b.split("\n")): d.text((600,y+30+j*42),ln,font=f(26,j==0),fill=FG)
    caption(d,"cloudFiles.schemaEvolutionMode: choose on purpose; also set rescuedDataColumn")
    return save(im,"schema_modes")

# ---------------- Module 9: silver ----------------
def silver_flow():
    im,d=canvas()
    steps=[("bronze.trips","strings, as sent",ORANGE),("1 TYPE","try_cast → NULL\nnot crash",AZL),("2 CHECK","rules → _errors[]",PURPLE),
           ("3 DEDUP","1 row per trip_id\n(latest updated_at)",YELLOW),("4 MERGE","upsert into\nsilver.trips",GREEN)]
    for i,(a,b,col) in enumerate(steps):
        x0=30+i*345
        d.rounded_rectangle([x0,120,x0+300,360],16,outline=col,width=4)
        d.text((x0+150,170),a,font=f(30,True),fill=col,anchor="mm")
        for j,ln in enumerate(b.split("\n")): d.text((x0+150,240+j*38),ln,font=f(24),fill=FG,anchor="mm")
        if i: arrow(d,(x0-45,240),(x0,240),color=FG,w=4)
    d.rounded_rectangle([720,450,1110,600],16,outline=RED,width=4)
    d.text((915,495),"silver.trips_quarantine",font=f(26,True),fill=RED,anchor="mm")
    d.text((915,545),"bad rows + WHY (_errors)",font=f(22),fill=FG,anchor="mm")
    arrow(d,(870,360),(870,450),color=RED,w=4)
    d.text((1180,480),"never silently drop:",font=f(26,True),fill=YELLOW)
    d.text((1180,520),"count it, keep it, alert on it",font=f(24),fill=FG)
    caption(d,"Silver: typed, valid, one row per key. Bad rows go to quarantine with a reason.")
    return save(im,"silver_flow")

def scd_types():
    im,d=canvas()
    def table(x0,title,col,rows,hl=()):
        d.text((x0,60),title,font=f(32,True),fill=col)
        hdr=rows[0]; cw=[120,150,130,150,150,90][:len(hdr)]
        y=120
        for ri,r in enumerate(rows):
            x=x0
            if ri in hl: d.rectangle([x0-8,y-6,x0+sum(cw),y+40],fill=(60,50,20))
            for ci,c in enumerate(r):
                d.text((x,y),str(c),font=f(22,ri==0),fill=MUTED if ri==0 else FG); x+=cw[ci]
            y+=50
    table(40,"SCD Type 1: overwrite",AZL,[("driver","city","rating"),("D0003","Manchester","4.37 → 4.99")],hl=(1,))
    d.text((40,250),"history lost · fine for corrections,",font=f(24),fill=MUTED); d.text((40,285),"ratings, typos",font=f(24),fill=MUTED)
    table(640,"SCD Type 2: new row per change",GREEN,[("key","driver","city","from","to","current"),(1,"D0001","Birmingham","12-01","12-15","false"),("new","D0001","Leeds","12-15","—","true")],hl=(2,))
    d.text((640,320),"history kept · facts join on driver_key → trips stay in the city at trip time",font=f(24),fill=MUTED)
    d.rounded_rectangle([40,420,W-40,620],16,fill=(25,45,70))
    d.text((80,450),"Choose per COLUMN, not per table:",font=f(30,True),fill=YELLOW)
    d.text((80,500),"city, vehicle → Type 2 (reports by city must not move old trips)",font=f(26),fill=FG)
    d.text((80,545),"rating, phone → Type 1 (nobody reports on yesterday's rating)",font=f(26),fill=FG)
    caption(d,"Slowly changing dimensions: overwrite, or keep a version per change")
    return save(im,"scd_types")

# ---------------- Module 10: gold ----------------
def star_schema():
    im,d=canvas()
    cx,cy=W//2,330
    d.rounded_rectangle([cx-230,cy-150,cx+230,cy+150],18,fill=(30,55,40),outline=GREEN,width=5)
    d.text((cx,cy-115),"gold.fct_trips",font=f(32,True),fill=GREEN,anchor="mm")
    d.text((cx,cy-75),"grain: 1 row per trip",font=f(22,True),fill=YELLOW,anchor="mm")
    for i,t in enumerate(["date_key · driver_key · city","fare_gbp · tip_gbp · distance_km","status · requested_at"]):
        d.text((cx,cy-25+i*40),t,font=f(22),fill=FG,anchor="mm")
    dims=[("dim_date",(170,120),"date_key · day_name · is_weekend"),("dim_driver (SCD2)",(1590,120),"driver_key · city · vehicle · valid_from/to"),
          ("dim_city",(170,540),"city · region · launch_date"),("dim_rider",(1590,540),"rider_key · segment (no PII!)")]
    for name,(x,y),sub in dims: d.line([(x,y),(cx,cy)],fill=LINE,width=3)
    for name,(x,y),sub in dims:
        d.rounded_rectangle([x-160,y-60,x+160,y+60],14,outline=AZL,width=4,fill=BOX)
        d.text((x,y-20),name,font=f(26,True),fill=AZL,anchor="mm")
        for j,ln in enumerate(_wrapw(d,sub,18,300)): d.text((x,y+15+j*24),ln,font=f(18),fill=MUTED,anchor="mm")
    d.rounded_rectangle([cx-230,cy-150,cx+230,cy+150],18,fill=(30,55,40),outline=GREEN,width=5)
    d.text((cx,cy-115),"gold.fct_trips",font=f(32,True),fill=GREEN,anchor="mm")
    d.text((cx,cy-75),"grain: 1 row per trip",font=f(22,True),fill=YELLOW,anchor="mm")
    for i,t in enumerate(["date_key · driver_key · city","fare_gbp · tip_gbp · distance_km","status · requested_at"]):
        d.text((cx,cy-25+i*40),t,font=f(22),fill=FG,anchor="mm")
    d.text((cx,680),"+ gold.agg_city_day: pre-aggregated for the dashboard's busiest page",font=f(26,True),fill=FG,anchor="mm")
    caption(d,"Star schema: one fact at a declared grain, dimensions around it, joined by keys")
    return save(im,"star_schema")

def pbi_modes():
    im,d=canvas()
    cols=[("Import",AZL,["copy into Power BI (VertiPaq)","fastest visuals","data as of last refresh","size + refresh limits"],"small/medium, refresh ≤ 8x/day"),
          ("DirectQuery",ORANGE,["every click = SQL query","always current","speed = your SQL warehouse","cost per query"],"big or must-be-live data"),
          ("Direct Lake",GREEN,["Fabric reads Delta/Parquet","in OneLake directly","import-like speed, no copy","Fabric capacity needed"],"you're on Fabric (shortcut to ADLS)")]
    for i,(a,col,lines,best) in enumerate(cols):
        x0=40+i*570
        d.rounded_rectangle([x0,40,x0+540,560],18,outline=col,width=4)
        d.text((x0+270,95),a,font=f(36,True),fill=col,anchor="mm")
        for j,t in enumerate(lines): d.text((x0+35,170+j*60),"• "+t,font=f(26),fill=FG)
        d.rounded_rectangle([x0+20,440,x0+520,530],12,fill=(35,40,55))
        d.text((x0+270,470),"best for",font=f(20),fill=MUTED,anchor="mm"); d.text((x0+270,505),best,font=f(22,True),fill=col,anchor="mm")
    caption(d,"Power BI storage modes: pick per table; composite models mix them")
    return save(im,"pbi_modes")

# ---------------- Module 11: orchestration ----------------
def job_dag():
    im,d=canvas()
    nodes={"ingest_trips":(200,200),"ingest_drivers":(200,460),"silver_trips":(640,200),"silver_dim_driver":(640,460),
           "gold_fct_trips":(1080,330),"gold_agg_city_day":(1460,200),"reconcile":(1460,460)}
    edges=[("ingest_trips","silver_trips"),("ingest_drivers","silver_dim_driver"),("silver_trips","gold_fct_trips"),
           ("silver_dim_driver","gold_fct_trips"),("gold_fct_trips","gold_agg_city_day"),("gold_fct_trips","reconcile"),("gold_agg_city_day","reconcile")]
    for a,b in edges:
        (x1,y1),(x2,y2)=nodes[a],nodes[b]
        if x1 == x2: arrow(d,(x1,y1+50),(x2,y2-50),color=LINE,w=3)
        else: arrow(d,(x1+165,y1),(x2-165,y2),color=LINE,w=3)
    cols={"ingest":ORANGE,"silver":AZL,"gold":GREEN,"reconcile":YELLOW}
    for k,(x,y) in nodes.items():
        col=[c for p,c in cols.items() if k.startswith(p)][0]
        d.rounded_rectangle([x-165,y-50,x+165,y+50],14,outline=col,width=4,fill=BOX)
        d.text((x,y),k,font=f(24,True),fill=col,anchor="mm")
    d.text((W//2,600),"one job · 7 tasks · parameters: catalog, run_date · retries on ingest · repair = re-run failed + downstream only",font=f(24),fill=FG,anchor="mm")
    caption(d,"The RideFlow daily job as a DAG: tasks run when everything they depend on succeeded")
    return save(im,"job_dag")

def orch_choice():
    im,d=canvas()
    d.text((W//2,50),"Who is the orchestrator?",font=f(36,True),fill=FG,anchor="mm")
    opts=[("ADF → Databricks job",ORANGE,["ADF owns the schedule + on-prem copy","one 'Databricks Job' activity per job","not one activity per notebook!","good when ADF already runs the estate"]),
          ("Databricks Jobs only",PURPLE,["schedule, file-arrival, table triggers","repair runs, task values, for-each","bundles: jobs as code in Git","good when ingestion is in Databricks too"]),
          ("Both (common)",GREEN,["ADF: copy on-prem → landing","then triggers ONE Databricks job","Databricks: bronze → silver → gold","one owner per step; one alert route"])]
    for i,(a,col,lines) in enumerate(opts):
        x0=40+i*570
        d.rounded_rectangle([x0,110,x0+540,560],18,outline=col,width=4)
        d.text((x0+270,160),a,font=f(30,True),fill=col,anchor="mm")
        for j,t in enumerate(lines): d.text((x0+30,230+j*70),"• "+t,font=f(24),fill=FG)
    caption(d,"Pick one place that owns each dependency; never chain 40 notebook activities")
    return save(im,"orch_choice")
