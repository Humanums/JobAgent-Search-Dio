"""Persistência de arquivos JSON locais compartilhados pelo web app e CLI."""

import errno
import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class ErroPersistencia(ValueError):
    """Falha de leitura, validação ou gravação dos dados locais."""


def _rejeitar_constante(valor):
    raise ValueError(f"Constante JSON inválida: {valor}")


def ler_json(caminho):
    caminho = Path(caminho)
    try:
        with caminho.open(encoding="utf-8-sig") as arquivo:
            return json.load(arquivo, parse_constant=_rejeitar_constante)
    except (ValueError, RecursionError) as erro:
        raise ErroPersistencia(f"{caminho.name} contém JSON inválido.") from erro


def ler_lista_json(caminho):
    try:
        dados = ler_json(caminho)
    except FileNotFoundError:
        return []
    except OSError as erro:
        raise ErroPersistencia(f"Não foi possível ler {caminho.name}.") from erro

    if not isinstance(dados, list):
        raise ErroPersistencia(f"{caminho.name} deve conter uma lista JSON.")
    return dados


def _tentar_bloqueio(arquivo):
    if os.name == "nt":
        arquivo.seek(0)
        msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def bloquear_json(caminho, timeout=5):
    # O arquivo de lock permanece no disco para todos disputarem o mesmo lock.
    caminho = Path(caminho).resolve()
    lock = caminho.with_name(caminho.name + ".lock")
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        arquivo = lock.open("ab")
    except OSError as erro:
        raise ErroPersistencia(
            f"Não foi possível abrir o bloqueio de {caminho.name}."
        ) from erro

    with arquivo:
        limite = time.monotonic() + timeout
        while True:
            try:
                _tentar_bloqueio(arquivo)
                break
            except OSError as erro:
                if erro.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise ErroPersistencia(
                        f"Não foi possível bloquear {caminho.name}."
                    ) from erro
                if time.monotonic() >= limite:
                    raise ErroPersistencia(
                        f"{caminho.name} está em uso. Tente novamente."
                    ) from erro
                time.sleep(0.05)
        # Fechar o descritor libera o bloqueio, inclusive em caso de falha.
        yield


def gravar_json_atomico(caminho, dados, *, indent=4):
    caminho = Path(caminho)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=caminho.parent,
            prefix=caminho.name + ".",
            suffix=".tmp",
            delete=False,
        ) as arquivo:
            temporario = Path(arquivo.name)
            json.dump(dados, arquivo, ensure_ascii=False, indent=indent, allow_nan=False)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    except (OSError, ValueError, TypeError) as erro:
        raise ErroPersistencia(f"Não foi possível gravar {caminho.name}.") from erro
    finally:
        if temporario is not None:
            try:
                temporario.unlink(missing_ok=True)
            except OSError:
                pass
