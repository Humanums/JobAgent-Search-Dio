class Job:
    def __init__(self, titulo, empresa, descricao, link="", modelo_trabalho="", *,
                 id_fonte=None, links_alternativos=(), metadados=None):
        self.titulo = titulo
        self.empresa = empresa
        self.descricao = descricao
        self.link = link
        self.modelo_trabalho = modelo_trabalho
        self.id_fonte = id_fonte
        self.links_alternativos = links_alternativos
        self.metadados = dict(metadados or {})
