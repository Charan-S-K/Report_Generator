class letter:
  def __init__(self):
    self.template = r"""
    \documentclass[12pt,a4paper]{article}
    \usepackage[
        a4paper,
        top=1.8cm,
        bottom=1.8cm,
        left=2.2cm,
        right=2.2cm
    ]{geometry}
    \usepackage{setspace}
    \usepackage{enumitem}
    \usepackage{array}
    \usepackage{amssymb}
    \usepackage{tabularx}
    \usepackage{fancyhdr}
    \usepackage[T1]{fontenc}
    \usepackage{lmodern}
    \setlength{\parindent}{0pt}
    \setlength{\parskip}{5pt}
    \renewcommand{\arraystretch}{1.3}
    \begin{document}
    %<date>
    %<from>
    %<to>
    %<through>
    %<subject>
    %<ref>
    %<body>
    %<tab>
    %<request>
    %<thank>
    %<annux>
    %<copy>
    %<approve>
    \end{document}"""
  def add_date(self,date:str):
    self.day = r"""
    \begin{flushright}
    \textbf{Date: <day>}
    \end{flushright}
    \vspace{0.3cm}"""
    sam = self.day.replace("<day>",date)
    self.template = self.template.replace('%<date>',sam)

  def add_from(self,data:str):
    self.tem = r"""\begin{flushleft}
    \textbf{From:}\\
    %<data>
    \end{flushleft}
    \vspace{0.2cm}"""
    data = data.replace(r"\n",r"\\")
    sam = self.tem.replace("%<data>",data)
    self.template = self.template.replace('%<from>',sam)

  def add_to(self,data:str):
    self.tem = r"""\begin{flushleft}
    \textbf{To:}\\
    %<data>
    \end{flushleft}
    \vspace{0.2cm}"""
    data = data.replace(r"\n",r"\\")
    sam = self.tem.replace("%<data>",data)
    self.template = self.template.replace('%<to>',sam)
  def add_through(self,data:str):
    self.tem = r"""\begin{flushleft}
    \textbf{Through:}\\
    %<data>
    \end{flushleft}
    \vspace{0.4cm}"""
    data = data.replace(r"\n",r"\\")
    sam = self.tem.replace("%<data>",data)
    self.template = self.template.replace('%<through>',sam)

  def add_subject(self,sub:str):
    self.tem = r"""\textbf{Subject:} %<data>
\vspace{0.15cm}
"""
    sam =self.tem.replace("%<data>",sub)
    self.template = self.template.replace("%<subject>",sam)
  def add_ref(self,ref:str):
    self.tem = r"""\textbf{Reference:} %<data>
\vspace{0.35cm}
"""
    sam =self.tem.replace("%<data>",ref)
    self.template = self.template.replace("%<ref>",sam)

  def add_content(self,body:str,name:str=r"Sir/Madam"):
    self.tem = r"""Respected <name>,\\<data>
    \vspace{0.15cm}
"""
    sam = self.tem.replace("<name>",name)
    body = body.replace(r"\n",r"\\")
    sam = sam.replace("<data>",body)
    self.template = self.template.replace("%<body>",sam)

  def add_row(self,bf:list,data:list):
    self.tem1 = r"\textbf{<bf>} & <data>"
    block = r""""""
    for b,l in zip(bf,data):
      sam = self.tem1.replace("<bf>",b)
      sam=sam.replace("<data>",l)
      block+=(sam+r"""\\
      """)
    return block


  def add_table(self,data:list,bf:list=['Proposed Date','Time','Venue','Duration','Participants','Organized By']):
    self.tem = r"""
    \begin{tabularx}{\textwidth}{@{}l X@{}}
    <data>
\end{tabularx}

\vspace{0.25cm}
"""
    row = self.add_row(bf,data)
    sam = self.tem.replace("<data>",row)
    self.template = self.template.replace("%<tab>",sam)

  def add_thankBody(self,body:str):
    self.tem = r"""<data>
    \vspace{0.5cm}
"""
    body = body.replace(r"\n",r"\\")
    sam = self.tem.replace("<data>",body)
    self.template = self.template.replace("%<request>",sam)

  def add_thank(self,body:str):
    self.tem = r"""
\begin{flushright}
    Yours sincerely,\\[0.8cm]
    \textbf{[Signature]}\\
    <body>
\end{flushright}

\vspace{0.3cm}
"""
    body=body.replace(r"\n",r"\\")
    sam = self.tem.replace("<body>",body)
    self.template = self.template.replace("%<thank>",sam)

  def add_item(self,data:list):
    tem = r"""
    \item Annexure <i> -- <l>
    """
    block = r""""""
    for i in range(len(data)):
      sam = tem.replace("<i>",'I'*(i+1))
      sam = sam.replace('<l>',data[i])
      block += sam
    return block

  def add_annux(self,data:list):
    self.tem= r"""
\textbf{Annexures:}

\begin{enumerate}[leftmargin=1.2cm, nosep]
    <row>
\end{enumerate}

\vspace{0.2cm}
"""
    row = self.add_item(data)
    sam = self.tem.replace('<row>',row)
    self.template = self.template.replace("%<annux>",sam)

  def add_copy(self,name:list):
    self.tem = r"""
    \textbf{Copy to:}

\begin{enumerate}[leftmargin=1.2cm, nosep]
    <item>
\end{enumerate}
"""
    block = r""""""
    for i in name:
      sam = r"\item <d>".replace("<d>",i)
      block +=sam
    sam = self.tem.replace("<item>",block)
    self.template = self.template.replace("%<copy>",sam)


  def add_approve(self):
    self.tem = r"""\vspace{0.4cm}
\hrule
\vspace{0.3cm}

\begin{center}
    \textbf{\large APPROVAL SECTION}
\end{center}

\vspace{0.2cm}

\textbf{1. Approving Authority: Principal}

\vspace{0.15cm}

\begin{tabular}{@{}l}
    $\square$ Approved\\
    $\square$ Not Approved\\
    $\square$ Approved with Conditions
\end{tabular}

\vspace{0.2cm}

\textbf{Remarks:}

\rule{\textwidth}{0.4pt}

\vspace{0.35cm}

\rule{\textwidth}{0.4pt}

\vspace{0.35cm}

\begin{minipage}[t]{0.48\textwidth}
    \textbf{Signature:} \rule{4cm}{0.4pt}\\[0.4cm]
    \textbf{Name:} \rule{4cm}{0.4pt}
\end{minipage}
\hfill
\begin{minipage}[t]{0.48\textwidth}
    \textbf{Designation:} \rule{3cm}{0.4pt}\\[0.4cm]
    \textbf{Date:} \rule{4cm}{0.4pt}
\end{minipage}

\vspace{0.5cm}

\hrule

\vspace{0.4cm}

\textbf{2. Approving Authority: Dean Student Welfare}

\vspace{0.15cm}

\begin{tabular}{@{}l}
    $\square$ Approved\\
    $\square$ Not Approved\\
    $\square$ Approved with Conditions
\end{tabular}

\vspace{0.2cm}

\textbf{Remarks:}

\rule{\textwidth}{0.4pt}

\vspace{0.35cm}

\rule{\textwidth}{0.4pt}

\vspace{0.35cm}

\begin{minipage}[t]{0.48\textwidth}
    \textbf{Signature:} \rule{4cm}{0.4pt}\\[0.4cm]
    \textbf{Name:} \rule{4cm}{0.4pt}
\end{minipage}
\hfill
\begin{minipage}[t]{0.48\textwidth}
    \textbf{Designation:} \rule{3cm}{0.4pt}\\[0.4cm]
    \textbf{Date:} \rule{4cm}{0.4pt}
\end{minipage}"""
    self.template = self.template.replace("%<approve>",self.tem)

  def get_template(self):
    return self.template

  def __str__(self):
    return self.template