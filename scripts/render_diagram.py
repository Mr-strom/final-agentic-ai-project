"""Render the workflow as a readable PNG using Pillow; no online rendering required."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent
im = Image.new("RGB", (1600, 1600), "#f3f6fb")
d = ImageDraw.Draw(im)
fonts = Path("C:/Windows/Fonts")
def font(size, bold=False):
    name = fonts / ("segoeuib.ttf" if bold else "segoeui.ttf")
    return ImageFont.truetype(str(name), size) if name.exists() else ImageFont.load_default(size=size)

d.text((70, 45), "Campus Helpdesk Assistant", font=font(49, True), fill="#142a45")
d.text((72, 110), "Multi-agent RAG  |  A2A  |  Human approval  |  Verified email", font=font(25), fill="#52657c")

boxes = {
 "student": (525, 190, 1075, 265, "Student enquiry · API / n8n / Streamlit", "#153e74"),
 "classify": (525, 315, 1075, 390, "Enquiry Agent · classify", "#153e74"),
 "retrieve": (525, 440, 1075, 515, "ChromaDB · retrieve policy evidence", "#153e74"),
 "specialist": (90, 590, 720, 680, "Sufficient evidence\nA2A specialist · cited draft", "#176b75"),
 "missing": (880, 590, 1510, 680, "Missing evidence\nEscalate to staff", "#986022"),
 "review": (90, 735, 720, 825, "Compare circulars · Response Reviewer\nVerify relevance and citations", "#176b75"),
 "staff": (880, 735, 1510, 825, "Staff interrupt · SQLite checkpoint", "#986022"),
 "final": (90, 940, 720, 1030, "Approved / auto-approved answer", "#246849"),
 "reject": (880, 940, 1510, 1030, "Rejected · reason saved · no email", "#9b4141"),
 "log": (90, 1080, 720, 1160, "SQLite + CSV ticket log", "#45566c"),
 "smtp": (90, 1210, 720, 1290, "n8n webhook · SMTP email", "#246849"),
 "imap": (90, 1340, 720, 1420, "IMAP · check exact ticket subject", "#246849"),
 "receipt": (880, 1340, 1510, 1420, "Receipt status · SQLite / CSV / JSONL", "#45566c"),
}
def arrow(points, label=None, at=None):
    d.line(points, fill="#62758a", width=5, joint="curve")
    (x0,y0),(x,y)=points[-2:]
    import math
    a=math.atan2(y-y0,x-x0)
    d.polygon([(x,y),(x-15*math.cos(a-0.5),y-15*math.sin(a-0.5)),(x-15*math.cos(a+0.5),y-15*math.sin(a+0.5))],fill="#62758a")
    if label:
        d.text(at,label,font=font(22,True),fill="#34465b",anchor="mm")
arrow([(800,265),(800,315)])
arrow([(800,390),(800,440)])
arrow([(800,515),(800,550),(405,550),(405,590)])
arrow([(800,515),(800,550),(1195,550),(1195,590)])
arrow([(405,680),(405,735)])
arrow([(1195,680),(1195,735)])
arrow([(720,780),(880,780)],"Conflict / exception",(800,715))
arrow([(405,825),(405,940)],"Clean",(347,884))
arrow([(1195,825),(1195,880),(620,880),(620,940)],"Approve / edit",(855,855))
arrow([(1195,825),(1195,940)],"Reject",(1260,887))
arrow([(405,1030),(405,1080)])
arrow([(405,1160),(405,1210)])
arrow([(405,1290),(405,1340)])
arrow([(720,1380),(880,1380)])
for x1,y1,x2,y2,label,color in boxes.values():
    d.rounded_rectangle((x1,y1,x2,y2), radius=15, fill=color)
    d.multiline_text(((x1+x2)//2,(y1+y2)//2),label,font=font(25,True),anchor="mm",align="center",fill="white",spacing=7)
d.text((70,1515),"Local deployment diagram · actual receipt status changes only after an IMAP match.",font=font(23),fill="#52657c")
im.save(root / "docs" / "workflow_diagram.png")
