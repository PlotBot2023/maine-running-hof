"""Phone layouts for the Eras, Badges and Times style pages (the owner, 2026-11-30: "Make the phone version viewable").

Under 760 px wide a page stops being one fixed screen: its panels stack in one column and the page scrolls. Each
panel keeps a set height, so the page's own fit-and-page script works as it does on a desktop. `with_phone(html,
name)` adds the page's block before </style>; a desktop never sees it.
"""

HEAD = """
/* ---------- a phone (phone_css.py): one column that scrolls ---------- */
@media (max-width:760px){
html,body{height:auto!important;overflow:visible!important;overflow-x:hidden!important}
"""

PAGES: dict[str, str] = {}


def with_phone(html: str, name: str) -> str:
    css = PAGES.get(name)
    if not css:
        return html
    return html.replace("</style>", HEAD + css + "}\n</style>", 1)


PAGES["eras_A"] = """
.app{display:block!important;height:auto!important}
.top{flex-wrap:wrap;height:auto;gap:10px;padding:10px 12px}
.top .ttl h1{font-size:28px;white-space:normal}.top-r{flex-wrap:wrap;gap:8px}
.board{display:block!important;padding:10px!important}
.r-eras{grid-template-columns:minmax(0,1fr)!important;gap:10px}
.r-eras>*{height:auto;min-height:0}
.era .p-strip{flex-wrap:wrap;height:auto;gap:8px;align-items:flex-start}
.era .p-ttl{flex:1 1 60%}.era .p-ttl h2{white-space:normal!important;font-size:30px!important}
.era .caps.row{grid-auto-flow:row!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:8px}
.era .p-low{grid-template-columns:minmax(0,1fr)!important;gap:10px}
.era .p-low>*{min-height:0}.era .facegrid{justify-content:center}
.board>.road{margin:12px 0}
.r-decs{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:10px}
.r-decs>*{height:300px}
.dpage,.tpage{position:fixed!important;inset:6px!important;overflow-y:auto}
.d-body,.tp{grid-template-columns:minmax(0,1fr)!important}
.d-left{height:560px}.d-right{height:620px}
.tiles{grid-template-columns:repeat(2,minmax(0,1fr))!important}
"""

PAGES["eras_B"] = """
.app{display:block!important;height:auto!important;padding:10px!important}
header{flex-wrap:wrap;height:auto!important;gap:8px}header h1{font-size:28px;white-space:normal}
.hdr-right{flex-wrap:wrap;gap:8px}
main{display:block!important}
main>.left{display:block!important;height:auto;margin-bottom:10px;min-width:0}
main>.left>.panel{min-width:0;width:auto;margin-bottom:10px}
main>.left>.river{height:560px;overflow-x:auto;-webkit-overflow-scrolling:touch}
main>.left>.river>.well{min-width:760px}
main>.left>.classes{height:auto}
.keyrow{flex-wrap:wrap;height:auto;gap:6px}
.rv-title{font-size:24px!important;white-space:normal}
.panel-hd{flex-wrap:wrap;height:auto;gap:6px}.panel-hd>*{white-space:normal;min-width:0;max-width:100%}
.hd-tools{flex-wrap:wrap;gap:6px}
.lanes{overflow-x:auto!important;-webkit-overflow-scrolling:touch}
main>.rail{display:block!important;height:auto}
main>.rail>.era{height:auto;margin-bottom:10px}
"""

PAGES["eras_C"] = """
.app{display:block!important;height:auto!important;padding:10px!important}
.app>*{margin-bottom:10px}
nav.road{overflow-x:auto;flex-wrap:nowrap;scrollbar-width:none;gap:6px}
nav.road>*{flex:none}
.hero{display:block!important;height:auto!important;padding-bottom:22px}
.hero .ttl{font-size:46px!important;line-height:1!important;white-space:normal}
.hero .hrows{display:block!important;margin-top:10px}
.hero .hrow,.hero .hrow.two{display:block!important;margin-bottom:12px}
.hero .hrow>.lbl{flex-direction:row;gap:10px;align-items:baseline;margin-bottom:6px}
.hero .hrow>.lanes,.hero .hrow>.caps{display:flex!important;flex-wrap:wrap;gap:8px;overflow:visible!important;height:auto!important}
.pnl .ph{flex-wrap:wrap;height:auto;gap:8px}
.pnl .ph .pager{margin-left:0;flex:1 1 100%;justify-content:space-between}
.pbtn{min-height:44px!important;padding:0 12px!important;font-size:20px!important}
.pnl .ph .pager{max-width:100%;min-width:0}.pg{font-size:18px!important}
.hero .caps>.cap2{flex:1 1 40%;min-width:140px}
main.body{display:block!important}
main.body>.pnl{height:980px;margin-bottom:10px}
main.body>.pnl.foot{height:720px}
"""

PAGES["badges_A"] = """
:root{--cols:4}
body{display:block!important;padding:10px!important}
body>header{flex-wrap:wrap;height:auto;gap:8px}
body>header .brand{flex:1 1 100%}body>header h1{font-size:26px;white-space:normal}
body>header .ctl{flex-wrap:wrap;gap:8px}
main#hall{display:block!important}
body>header .brand{flex-wrap:wrap;gap:6px}body>header .brand *{white-space:normal}
body>header .ctl>*{flex:0 0 auto}
main#hall>#hero{display:block!important;height:auto!important;margin-bottom:10px}
#hero>.hcard{height:470px;margin-bottom:10px}
#hero>.case{height:470px;margin-bottom:10px}
#hero>.clock{height:auto;min-height:150px}
main#hall>.plate{height:470px;margin-bottom:10px}
"""

PAGES["badges_B"] = """
.app{display:block!important;height:auto!important;padding:10px!important}
.banner{display:flex!important;flex-wrap:wrap;height:auto!important;gap:8px;padding:10px 10px 22px 20px!important}
.banner h1{font-size:28px;white-space:normal;flex:1 1 100%}
.banner .tray,.banner .stats{flex-wrap:wrap;max-width:100%}
main{display:block!important;margin-top:10px}
main>#grid{grid-template-columns:minmax(0,1fr)!important;grid-template-rows:none!important;grid-auto-rows:540px;height:auto!important;gap:10px;margin-bottom:10px}
main>.case{height:820px}
"""

PAGES["badges_C"] = """
.app{display:block!important;height:auto!important}
.top{flex-wrap:wrap;height:auto!important;gap:8px;padding:10px 12px!important}
.top .ttl{flex:1 1 100%}.top .ttl h1{font-size:28px;white-space:normal}
.top .clock,.top .pager{flex-wrap:wrap}
main{display:block!important;padding:10px!important}
main>#plates{height:900px;margin-bottom:10px}
main>#key{height:820px}
"""

PAGES["times_B"] = """
.page{display:block!important;height:auto!important;padding:10px!important}
.page>.who{height:940px;margin-bottom:10px}
.page>.race{height:900px}
.race .head{flex-wrap:wrap;gap:8px}.race .legend{flex-wrap:wrap}
"""

PAGES["times_C"] = """
.page{display:block!important;height:auto!important;padding:10px!important}
.hdr{display:block!important;height:auto!important;padding-bottom:20px}
.hdr .bib{margin-bottom:8px}.hdr .crests{flex-wrap:wrap;justify-content:flex-start;margin-top:8px}
.main{display:block!important}
.main>.shelf{height:820px;margin:10px 0}
.main>.torch{height:640px;margin-bottom:10px}
.main>#strip{height:auto;min-height:240px}
"""
