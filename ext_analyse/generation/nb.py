"""Petit utilitaire de génération des notebooks (texte d'interprétation dans interpN.py)."""
import os, subprocess, nbformat as nbf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class NB:
    def __init__(self, name, interp):
        self.path = os.path.join(ROOT, name)
        self.cells = []
        self.I = {}
        p = os.path.join(HERE, interp)
        if os.path.exists(p):
            exec(open(p).read(), self.I)

    def md(self, s):
        self.cells.append(nbf.v4.new_markdown_cell(s.strip()))

    def code(self, s):
        self.cells.append(nbf.v4.new_code_cell(s.strip()))

    def T(self, k):
        self.md(self.I.get(k, f'*(interprétation « {k} » à compléter après exécution)*'))

    def save(self, run=True):
        nb = nbf.v4.new_notebook(); nb.cells = self.cells
        nb.metadata['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
        nbf.write(nb, self.path)
        if run:
            r = subprocess.run(['jupyter', 'nbconvert', '--to', 'notebook', '--execute', '--inplace',
                                '--ExecutePreprocessor.timeout=1800', self.path], capture_output=True, text=True)
            print(r.returncode, r.stderr[-3000:])
