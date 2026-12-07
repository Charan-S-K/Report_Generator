import base64
import re

class report:
  def __init__(self):
    self.template=r"""
    \documentclass{article}
    \usepackage{tikz}
    \usetikzlibrary{calc} % Needed for coordinate math
    \usepackage{lipsum}   % Just for dummy text
    \usepackage{ragged2e}
    \usepackage[utf8]{inputenc}
    \usepackage{hyperref}
    \usepackage{setspace}
    \onehalfspacing
    \usepackage{titlesec}
    \usepackage{lmodern}
    \usepackage{fancyhdr}
    \usepackage{graphicx}
    \usepackage{amsmath,amssymb,amsfonts}
    \usepackage{cite}
    \titleformat*{\section}{\fontsize{16}{19.2}\selectfont\bfseries}
    \titleformat*{\subsection}{\fontsize{14}{16.8}\selectfont\bfseries}
    \pagestyle{fancy}
    %<<head>>
    %<<foot>>
    %<<renew>>
    \begin{document}
    \pagestyle{empty}
    %<<abstract>>
    %<F>
    \pagestyle{fancy}
    %<L>
    \setcounter{page}{1}
    %<<insert>>
    %<<ref>>
    \end{document}"""
    self.images = {}
    self.n = 0
    self.count_image = 0

  def add_page_border(self, border_num: int = 1, color: str = 'black', width: str = '1.5'):
    if '%<F>' in self.template and '%<L>' in self.template:
      self.template = re.sub(r'%<F>[\s\S]*?%<L>', '%<<border>>', self.template)
    else:
      self.template = self.template.replace(r"\pagestyle{fancy}", "%<<border>>")
    # Also remove any remaining pagestyle fancy in the preamble if set
    self.template = self.template.replace(r"\pagestyle{fancy}", "")
    sam = self.add_border(border_num=int(border_num), color=str(color), width=str(width))
    sam = r"""\AddToHook{shipout/background}{%
    """ + sam + """%
    }"""
    self.template = self.template.replace("%<<border>>", sam)

  def add_abstract(self,content:str,border:bool=False,border_two:bool=False):
    self.abstract = r"""\begin{abstract}
    \thispagestyle{empty}
    %<<border>>
    %<<content>>
    \end{abstract}
    \clearpage
    \tableofcontents
    \thispagestyle{empty}
    \newpage"""
    if border:
      sam = self.abstract.replace('%<<border>>',self.add_border())
    elif border_two:
      sam = self.abstract.replace('%<<border>>',self.add_border(2))
    else:
      sam = self.abstract.replace('%<<border>>','')
    sam = sam.replace('%<<content>>',content)
    #sam = self.template.replace('%<<content>>',content)

    self.template = self.template.replace('%<<abstract>>',sam)


  def add_border(self,border_num:int=1,color:str='black',width:str='1.5')->str:
    self.border = r"""\begin{tikzpicture}[remember picture, overlay]
    \draw[line width=<width>, <color>]
        ($(current page.north west) + (<x>cm,<y>cm)$)
        rectangle
        ($(current page.south east) + (<y>cm,<x>cm)$);
    \end{tikzpicture}"""
    l2 = ['2','2.1']
    if border_num==1:
      sam = self.border.replace('<width>',width)
      sam = sam.replace('<color>',color)
      sam = sam.replace('<x>','1')
      sam = sam.replace('<y>','-'+'1')
      return sam
    else:
      #sam = self.border.replace('<width>',width)
      sam = self.border.replace('<color>',color)
      block = r""""""
      for i in l2:
        sam1 = sam
        sam1 = sam1.replace('<x>',i)
        sam1 = sam1.replace('<y>','-'+i)
        block+=sam1
      block = block.replace('<width>',width if width else '1.5',1)
      block = block.replace('<width>','1',1)
      return block
  def add_head(self,index:str,text:str):
    self.head = r"""\fancyhead[<ind>]{<text>}
    %<<head>>"""
    sam = self.head.replace('<ind>',index)
    sam = sam.replace('<text>',text)
    self.template = self.template.replace('%<<head>>',sam)

  def add_foot(self,index:str,text:str):
    self.foot = r"""\fancyfoot[<ind>]{<text>}
    %<<foot>>"""
    sam = self.foot.replace('<ind>',index)
    sam = sam.replace('<text>',text)
    self.template = self.template.replace('%<<foot>>',sam)
  def add_renew_head_foot_width(self,side:str,width:str='0.4'):
    self.renew = r"""\renewcommand{<side>}{<w>}
    %<<renew>>"""
    if side=="head":
      sam = self.renew.replace('<side>',r'\headrulewidth')
      sam = sam.replace('<w>',width+'pt')
      self.template = self.template.replace('%<<renew>>',sam)
    else:
      sam = self.renew.replace('<side>',r'\footrulewidth')
      sam = sam.replace('<w>',width+'pt')
      self.template = self.template.replace('%<<renew>>',sam)
  def add_page_num(self,side:str='R'):
    self.add_foot(side,r'\thepage')

  def add_section(self,name:str,contain:str):
    self.section = r"""
    \section{<<name>>}
    %<<contain>>
    %<<subsection>>
    %<<insert>>
    """
    sam = self.section.replace('<<name>>',name)
    sam = sam.replace('%<<contain>>',contain)
    self.template = self.template.replace('%<<insert>>',sam)

  def add_content(self, con: str):
    self.template = self.template.replace('%<<insert>>', con + """
    %<<insert>>""")

  def add_cit(self, content: str, name: list) -> str:
    lt = ['[r' + str(i) + ']' for i in range(1, self.n + 1)]
    for l in lt:
      content = content.replace(l, r'\cite{' + name[lt.index(l)] + '}')
    return content

  def add_subsection(self,contain:list,names:list):
    self.subsection = r"""
    \subsection{<<name>>}
    %<<contains>>
    %<<insert>>
    """
    block = r""""""
    for i in range(len(names)):
      sam = self.subsection.replace('<<name>>',names[i])
      if contain is not None:
        sam = sam.replace('%<<contains>>',contain[i])
      block+=sam
    if '%<<insert>>' in self.template:
      self.template = self.template.replace('%<<insert>>', block, 1)
    else:
      self.template = self.template.replace('%<<subsection>>', block)

  def add_rows(self,head : list , data:list):
    self.colmun = [r"\textbf{<<h>>}"]
    self.row = [r""]

    col = self.colmun*len(head)
    row = self.row*len(data)

    for i in range(len(head)):
      col[i] = col[i].replace('<<h>>',head[i])
    for i in range(len(data)):
      row[i]='&'.join(map(str,data[i]))
    return col,row

  def add_table_full(self,columns:int,head:list,data : list,caption=None,label=None):
    return self.add_table(columns, head, data, caption=caption, label=label)

  def add_table(self,columns:int,head:list,data : list,caption=None,label=None):
    self.table = r"""
    \begin{table}[htbp]
    %<<caption>>
    %<<label>>
    \centering
    \begin{tabular}{<<columns>>}
    \hline
    %<<head>>
    %<<row>>
    \end{tabular}
    \end{table}
    %<<insert>>
    """
    self.caption = r"\caption{<<caption>>}"
    self.label = r"\label{tab:<<label>>}"
    col,row = self.add_rows(head,data)
    sam = self.table.replace('%<<caption>>',self.caption.replace('<<caption>>',caption))
    sam = sam.replace('%<<label>>',self.label.replace('<<label>>',label))
    c = '|c'*columns+'|'
    sam = sam.replace('<<columns>>',c)
    col = '&'.join(col)
    sam = sam.replace('%<<head>>',(col+r'\\ \hline'))
    for i in range(len(data)):
      sam = sam.replace('%<<row>>',(row[i]+r'\\ \hline  %<<row>>'))
    self.template = self.template.replace('%<<insert>>',sam)

  def add_reference(self,num:int,name:list,data:list,link:list):
    self.ref = r"""
    \begin{thebibliography}{00}
    %<<ref>>
    \end{thebibliography}
    """
    self.item = r"""\bibitem{<<n>>}
    %<<ref>> %<<link>>
    """
    block = r""""""
    for i in range(num):
      sam = self.item.replace('<<n>>',name[i])
      sam = sam .replace('%<<ref>>',data[i])
      if link[i] is not None:
        sam = sam.replace('%<<link>>',link[i])
      block+=sam
    sam = self.ref.replace('%<<ref>>',block)
    self.template = self.template.replace('%<<ref>>',sam)
    self.n = num
    self.template = self.add_cit(self.template, name)
    

  def add_equation(self,equation:list):
    self.equa = r"""
    \begin{equation}
    %<<e>>
    \end{equation}
    %<<insert>>
    """
    block = r""""""
    if len(equation)==1:
      block+=str(equation[0])
    else:
      for i in equation:
        block = i + r' \\ '+r"""
        """
    self.equa = self.equa.replace('%<<e>>',block)
    self.template = self.template.replace('%<<insert>>',self.equa)

  def add_uploaded_image(self, data: bytes, caption: str, fmt: str, width: str = "8cm"):
    """fmt comes from the UI toggle: 'jpg' or 'png'."""
    if not hasattr(self, "images"):
      self.images = {}
    fmt = fmt.lower().lstrip(".").replace("jpeg", "jpg")
    if fmt not in ("jpg", "png"):
      raise ValueError("Format must be jpg or png")

    ok = (fmt == "png" and data[:8] == b"\x89PNG\r\n\x1a\n") or \
         (fmt == "jpg" and data[:3] == b"\xff\xd8\xff")
    if not ok:
      raise ValueError(f"File is not a valid {fmt.upper()} image")

    key = f"image{len(self.images) + 1}"          # image1, image2, ...
    self.images[key] = base64.b64encode(data).decode()
    self.add_image(key, caption, width, fmt, caption)
    return key

  def get_payload(self):
    return {"texFileContent": self.template, **getattr(self, "images", {})}

  def add_image(self,name:str,title:str,width:str,type:str,cap:str):
    self.img = True
    self.format = r"""\begin{figure}[htbp]
    \centering
    \advGetImage{key = <<img>>, width=<<w>>, type = <<IMGTYPE>>}
    \caption{<<cap>>}
    \label{fig:<<fig>>}
    \end{figure}
    %<<insert>>
    """
    sam = self.format.replace('<<w>>', width)
    sam = sam.replace('<<IMGTYPE>>', type)
    sam = sam.replace('<<fig>>', name)             # label follows the key: fig:image1
    sam = sam.replace('<<cap>>', cap)
    sam = sam.replace('<<img>>', name)
    self.template = self.template.replace('%<<insert>>', sam, 1)

  def add_gen_image(self, name: str, caption: str, fig: str, width: str = '8cm'):
    self.image = r"""\begin{figure}[htbp]
    \centering
    \includegraphics[width=<w>]{<<name>>}
    \caption{<<cap>>}
    \label{fig:<<fig>>}
    \end{figure}
    %<<insert>>"""
    sam = self.image.replace('<<name>>', name)
    sam = sam.replace('<<cap>>', caption)
    sam = sam.replace('<<fig>>', fig)
    sam = sam.replace('<w>', width)
    self.template = self.template.replace('%<<insert>>', sam)

  def remove(self):
    self.template = self.template.replace(r"""%<F>
        \pagestyle{fancy}
        %<L>""",r"""\renewcommand{\headrulewidth}{0pt}""")

  def __str__(self):
    return self.template
  def get_template(self):
    return self.template
