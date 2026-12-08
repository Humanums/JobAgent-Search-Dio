from app.jobs.job import Job

def criar_vaga_manual(titulo, empresa, descricao, link="", modelo_trabalho="remoto"):
    return Job(titulo, empresa, descricao, link, modelo_trabalho)