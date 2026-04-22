import random
import re
import time
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import parse_qs, quote_plus, urlparse

import pandas as pd

try:
    from bs4 import BeautifulSoup
except ModuleNotFoundError:
    BeautifulSoup = None


NAME_KEYWORDS = ("nome", "responsavel", "responsável", "contato", "lead", "pessoa")
EMAIL_KEYWORDS = ("email", "e-mail", "mail")
COMPANY_KEYWORDS = ("empresa", "cliente", "companhia", "organizacao", "organização")
MAX_TEXTO = 120
CARGO_KEYWORDS = (
    "engenheiro",
    "analista",
    "gerente",
    "coordenador",
    "diretor",
    "consultor",
    "desenvolvedor",
    "estudante",
    "administrador",
    "tecnico",
    "técnico",
)


def limpar_texto(valor) -> str:
    """Remove quebras de linha, espacos extras e normaliza valores vazios."""
    if not valor:
        return ""

    texto = str(valor).replace("\n", " ").replace("\r", " ")
    texto = " ".join(texto.split()).strip()
    if texto.lower() in {"nan", "none"}:
        return ""
    return texto


def normalizar_coluna(valor) -> str:
    texto = limpar_texto(valor).lower()
    texto = (
        texto.replace("á", "a")
        .replace("à", "a")
        .replace("ã", "a")
        .replace("â", "a")
        .replace("é", "e")
        .replace("ê", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("ô", "o")
        .replace("õ", "o")
        .replace("ú", "u")
        .replace("ç", "c")
    )
    return texto


def limpar_prefixo_nome(nome: str) -> str:
    nome_limpo = limpar_texto(nome)
    if not nome_limpo:
        return ""

    return re.sub(r"^(sr\.?|sra\.?|srta\.?|dr\.?|dra\.?)\s+", "", nome_limpo, flags=re.IGNORECASE)


def esperar_aleatorio(minimo: int = 3, maximo: int = 10) -> None:
    time.sleep(random.uniform(minimo, maximo))


def resumir_texto(texto: str) -> str:
    texto_limpo = limpar_texto(texto)
    if not texto_limpo:
        return "nao achei"
    return texto_limpo[:MAX_TEXTO]


def normalizar_cargo_curto(texto: str) -> Optional[str]:
    texto_limpo = limpar_texto(texto)
    if not texto_limpo:
        return None

    stopwords = {"em", "na", "no", "nas", "nos", "para", "com", "since", "at"}
    palavras = []
    for palavra in texto_limpo.split():
        if palavras and palavra.lower() in stopwords:
            break
        palavras.append(palavra)

    cargo = limpar_texto(" ".join(palavras))
    return resumir_texto(cargo) if cargo else None


def extrair_cargo_do_titulo(titulo: str) -> Optional[str]:
    titulo_limpo = limpar_texto(titulo)
    if not titulo_limpo:
        return None

    titulo_limpo = titulo_limpo.replace("| LinkedIn", "").replace("LinkedIn", "").strip(" -|")
    partes = [limpar_texto(parte) for parte in titulo_limpo.split(" - ") if limpar_texto(parte)]

    if len(partes) >= 2:
        return normalizar_cargo_curto(partes[1])

    return None


def extrair_cargo_por_palavra_chave(texto: str) -> Optional[str]:
    texto_limpo = limpar_texto(texto)
    if not texto_limpo:
        return None

    for cargo in CARGO_KEYWORDS:
        padrao = rf"\b({re.escape(cargo)}(?:\s+[\wÀ-ÿ/&.-]+){{0,4}})\b"
        correspondencia = re.search(padrao, texto_limpo, flags=re.IGNORECASE)
        if correspondencia:
            return normalizar_cargo_curto(correspondencia.group(1))

    return None


def scroll_humano(driver) -> None:
    """Faz pequenos scrolls para reduzir comportamento robotico."""
    webdriver_exception = obter_webdriver_exception()
    try:
        passos = random.randint(2, 4)
        for _ in range(passos):
            deslocamento = random.randint(180, 420)
            driver.execute_script("window.scrollBy(0, arguments[0]);", deslocamento)
            time.sleep(random.uniform(0.8, 1.8))

        if random.choice((True, False)):
            driver.execute_script("window.scrollBy(0, arguments[0]);", -random.randint(80, 180))
            time.sleep(random.uniform(0.5, 1.2))
    except webdriver_exception:
        pass


def encontrar_linha_cabecalho(preview: pd.DataFrame) -> int:
    """Encontra a linha que mais se parece com cabecalho, mesmo que o arquivo tenha titulos em varias linhas."""
    melhor_indice = 0
    melhor_pontuacao = -1

    for indice, linha in preview.iterrows():
        pontuacao = 0
        for valor in linha.tolist():
            texto = normalizar_coluna(valor)
            if not texto:
                continue
            if any(chave in texto for chave in NAME_KEYWORDS):
                pontuacao += 3
            if any(chave in texto for chave in EMAIL_KEYWORDS):
                pontuacao += 3
            if any(chave in texto for chave in COMPANY_KEYWORDS):
                pontuacao += 3
        if pontuacao >= melhor_pontuacao:
            melhor_pontuacao = pontuacao
            melhor_indice = indice

    return melhor_indice


def construir_cabecalhos(preview: pd.DataFrame, linha_base: int) -> list[str]:
    """
    Combina ate 2 linhas de cabecalho porque a planilha pode trazer categorias
    na linha anterior e o nome do campo na linha seguinte.
    """
    linhas = []
    if linha_base > 0:
        linhas.append(preview.iloc[linha_base - 1].tolist())
    linhas.append(preview.iloc[linha_base].tolist())

    total_colunas = len(preview.columns)
    cabecalhos = []

    for coluna in range(total_colunas):
        partes = []
        for linha in linhas:
            if coluna >= len(linha):
                continue
            valor = limpar_texto(linha[coluna])
            if valor and valor.lower() != "nan":
                partes.append(valor)

        if not partes:
            cabecalhos.append(f"coluna_{coluna}")
            continue

        cabecalho = " ".join(dict.fromkeys(partes))
        cabecalhos.append(cabecalho)

    return cabecalhos


def identificar_colunas(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    mapeamento = {"nome": None, "email": None, "empresa": None}

    for coluna in df.columns:
        coluna_normalizada = normalizar_coluna(coluna)

        if mapeamento["nome"] is None and any(chave in coluna_normalizada for chave in NAME_KEYWORDS):
            mapeamento["nome"] = coluna
        if mapeamento["email"] is None and any(chave in coluna_normalizada for chave in EMAIL_KEYWORDS):
            mapeamento["email"] = coluna
        if mapeamento["empresa"] is None and any(chave in coluna_normalizada for chave in COMPANY_KEYWORDS):
            mapeamento["empresa"] = coluna

    return mapeamento


def carregar_planilha(caminho_arquivo: str | Path) -> Tuple[pd.DataFrame, Dict[str, Optional[str]]]:
    """
    Lê o Excel mesmo quando o cabecalho está deslocado e identifica automaticamente
    as colunas principais.
    """
    caminho = Path(caminho_arquivo)
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo nao encontrado: {caminho}")

    preview = pd.read_excel(caminho, header=None, nrows=10)
    linha_cabecalho = encontrar_linha_cabecalho(preview)
    cabecalhos = construir_cabecalhos(preview, linha_cabecalho)

    df = pd.read_excel(caminho, header=None, skiprows=linha_cabecalho + 1)
    df.columns = cabecalhos[: len(df.columns)]
    df = df.dropna(how="all").reset_index(drop=True)

    for coluna in df.columns:
        df[coluna] = df[coluna].apply(limpar_texto)

    mapeamento = identificar_colunas(df)

    if mapeamento["empresa"]:
        df[mapeamento["empresa"]] = (
            df[mapeamento["empresa"]]
            .replace("", pd.NA)
            .ffill()
            .fillna("")
        )

    if not mapeamento["nome"] or not mapeamento["email"]:
        raise ValueError(
            "Nao foi possivel identificar automaticamente as colunas de nome e email. "
            "Verifique o layout da planilha."
        )

    return df, mapeamento


def obter_selenium_componentes():
    try:
        from selenium import webdriver
        from selenium.common.exceptions import TimeoutException, WebDriverException
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait
    except ModuleNotFoundError as erro:
        raise ModuleNotFoundError(
            "Dependencia ausente: selenium. Instale com 'pip install selenium'."
        ) from erro

    return webdriver, TimeoutException, WebDriverException, Options, By, EC, WebDriverWait


def obter_webdriver_exception():
    try:
        _, _, web_driver_exception, _, _, _, _ = obter_selenium_componentes()
        return web_driver_exception
    except ModuleNotFoundError:
        return Exception


def configurar_driver(headless: bool = False):
    webdriver, _, _, Options, _, _, _ = obter_selenium_componentes()
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_argument("--lang=pt-BR")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    if headless:
        options.add_argument("--headless=new")

    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(40)
    driver.execute_script(
        """
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
        """
    )
    return driver


def aguardar_login_linkedin(driver) -> None:
    driver.get("https://www.linkedin.com/login")
    print("\nFaça login manualmente no LinkedIn no navegador aberto.")
    input("Depois do login, pressione Enter para continuar...")


def montar_query(nome: str, empresa: str = "") -> str:
    nome_limpo = limpar_prefixo_nome(nome)
    empresa_limpa = limpar_texto(empresa)

    if empresa_limpa:
        return f"{nome_limpo} {empresa_limpa} linkedin"
    return f"{nome_limpo} linkedin"


def montar_query_fallback(nome: str, empresa: str = "") -> str:
    nome_limpo = limpar_prefixo_nome(nome)
    empresa_limpa = limpar_texto(empresa)

    if empresa_limpa:
        return f"{nome_limpo} {empresa_limpa} site:linkedin.com/in"
    return f"{nome_limpo} site:linkedin.com/in"


def extrair_url_google(href: str) -> Optional[str]:
    if not href:
        return None

    if "linkedin.com/in/" in href:
        return href

    if href.startswith("/url?"):
        query = parse_qs(urlparse(href).query)
        url = query.get("q", [None])[0]
        if url and "linkedin.com/in/" in url:
            return url

    return None


def extrair_primeiro_resultado_google(page_source: str) -> Optional[Dict[str, str]]:
    if BeautifulSoup is None:
        return None

    soup = BeautifulSoup(page_source, "html.parser")
    for bloco in soup.select("div.g, div.MjjYud"):
        link = bloco.select_one("a[href]")
        if not link:
            continue

        destino = extrair_url_google(link.get("href"))
        if not destino:
            continue

        titulo = ""
        snippet = ""
        titulo_tag = bloco.select_one("h3")
        snippet_tag = bloco.select_one("div.VwiC3b, div.yXK7lf, div[data-sncf='1']")

        if titulo_tag:
            titulo = limpar_texto(titulo_tag.get_text(" ", strip=True))
        if snippet_tag:
            snippet = limpar_texto(snippet_tag.get_text(" ", strip=True))

        return {"url": destino, "titulo": titulo, "descricao": snippet}

    for link in soup.select("a[href]"):
        destino = extrair_url_google(link.get("href"))
        if destino:
            titulo = ""
            titulo_tag = link.select_one("h3")
            if titulo_tag:
                titulo = limpar_texto(titulo_tag.get_text(" ", strip=True))
            return {"url": destino, "titulo": titulo, "descricao": ""}

    return None


def extrair_primeiro_resultado_google_selenium(driver) -> Optional[Dict[str, str]]:
    _, _, web_driver_exception, _, By, _, _ = obter_selenium_componentes()
    try:
        titulos = driver.find_elements(By.CSS_SELECTOR, "h3")
        for titulo_elemento in titulos:
            titulo = limpar_texto(titulo_elemento.text)
            if not titulo:
                continue

            try:
                link = titulo_elemento.find_element(By.XPATH, "./ancestor::a[1]")
            except web_driver_exception:
                continue

            destino = extrair_url_google(link.get_attribute("href"))
            if destino:
                return {"url": destino, "titulo": titulo, "descricao": ""}
    except web_driver_exception:
        return None

    return None


def executar_busca_google(driver, query: str) -> Optional[Dict[str, str]]:
    _, timeout_exception, web_driver_exception, _, By, EC, WebDriverWait = obter_selenium_componentes()
    url_busca = f"https://www.google.com/search?q={quote_plus(query)}&hl=pt-BR"

    try:
        driver.get(url_busca)
        esperar_aleatorio()
        scroll_humano(driver)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
    except (timeout_exception, web_driver_exception):
        return None

    resultado = extrair_primeiro_resultado_google(driver.page_source)
    if resultado:
        return resultado

    return extrair_primeiro_resultado_google_selenium(driver)


def buscar_google(driver, nome: str, empresa: str = "") -> Optional[Dict[str, str]]:
    query_principal = montar_query(nome, empresa)
    resultado = executar_busca_google(driver, query_principal)
    if resultado:
        return resultado

    query_fallback = montar_query_fallback(nome, empresa)
    return executar_busca_google(driver, query_fallback)


def buscar_linkedin(driver, nome: str, empresa: str = "") -> Optional[str]:
    resultado = buscar_google(driver, nome, empresa)
    if not resultado:
        return None
    return resultado.get("url")


def buscar_texto_por_seletores(soup: BeautifulSoup, seletores: list[str]) -> str:
    for seletor in seletores:
        elemento = soup.select_one(seletor)
        if elemento:
            texto = limpar_texto(elemento.get_text(" ", strip=True))
            if texto:
                return texto
    return ""


def extrair_secao_sobre(soup: BeautifulSoup) -> str:
    seletores = [
        "section.core-section-container p",
        "section[data-section='summary'] div",
        "section.about div",
        "div.core-section-container__content p",
    ]

    for seletor in seletores:
        for elemento in soup.select(seletor):
            texto = limpar_texto(elemento.get_text(" ", strip=True))
            if len(texto) > 30 and "linkedin" not in texto.lower():
                return texto

    for titulo in soup.find_all(["h2", "h3"]):
        titulo_texto = normalizar_coluna(titulo.get_text(" ", strip=True))
        if titulo_texto in {"sobre", "about"}:
            bloco = titulo.find_parent("section")
            if bloco:
                texto = limpar_texto(bloco.get_text(" ", strip=True))
                texto = texto.replace("Sobre", "").replace("About", "").strip()
                if texto:
                    return texto

    return ""


def buscar_texto_selenium(driver, seletores_css: list[str]) -> str:
    _, _, web_driver_exception, _, By, _, _ = obter_selenium_componentes()
    for seletor in seletores_css:
        try:
            elementos = driver.find_elements(By.CSS_SELECTOR, seletor)
        except web_driver_exception:
            continue

        for elemento in elementos:
            texto = limpar_texto(elemento.text)
            if texto:
                return texto

    return ""


def extrair_secao_sobre_selenium(driver) -> str:
    seletores = [
        "section.core-section-container p",
        "section[data-section='summary'] div",
        "section.about div",
        "div.core-section-container__content p",
    ]
    return buscar_texto_selenium(driver, seletores)


def extrair_dados(
    driver,
    url_perfil: str,
    titulo_google: str = "",
    descricao_google: str = "",
) -> Tuple[str, str]:
    cargo_google = extrair_cargo_do_titulo(titulo_google)
    descricao_curta = resumir_texto(descricao_google) if descricao_google else "nao achei"

    if cargo_google:
        return cargo_google, descricao_curta

    _, timeout_exception, web_driver_exception, _, By, EC, WebDriverWait = obter_selenium_componentes()
    try:
        driver.get(url_perfil)
        esperar_aleatorio()
        scroll_humano(driver)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
    except (timeout_exception, web_driver_exception):
        return "nao achei", "nao achei"

    seletores_cargo = [
        "div.top-card-layout__headline",
        "h2.top-card-layout__headline",
        ".text-body-medium.break-words",
        ".top-card-layout__first-subline",
    ]

    if BeautifulSoup is not None:
        soup = BeautifulSoup(driver.page_source, "html.parser")
        cargo = buscar_texto_por_seletores(soup, seletores_cargo)
        descricao = extrair_secao_sobre(soup)

        if not cargo:
            meta_description = soup.find("meta", attrs={"name": "description"})
            if meta_description:
                cargo = limpar_texto(meta_description.get("content"))
    else:
        cargo = buscar_texto_selenium(driver, seletores_cargo)
        descricao = extrair_secao_sobre_selenium(driver)
        if not cargo:
            try:
                meta_description = driver.find_element(By.CSS_SELECTOR, "meta[name='description']")
                cargo = limpar_texto(meta_description.get_attribute("content"))
            except web_driver_exception:
                cargo = ""

    cargo = (
        extrair_cargo_por_palavra_chave(cargo)
        or extrair_cargo_por_palavra_chave(descricao)
        or resumir_texto(cargo)
        or "nao achei"
    )
    descricao = resumir_texto(descricao) if descricao else descricao_curta

    if not cargo or cargo == "nao achei":
        cargo = extrair_cargo_por_palavra_chave(descricao_google)

    if not cargo:
        cargo = resumir_texto(descricao_google)

    if not cargo:
        cargo = "nao achei"

    if not descricao:
        descricao = "nao achei"

    return cargo, descricao


def extrair_dados_perfil(driver, url_perfil: str) -> Tuple[str, str]:
    return extrair_dados(driver, url_perfil)


def salvar_resultado(df: pd.DataFrame, caminho_saida: str | Path) -> None:
    caminho = Path(caminho_saida)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(caminho, index=False)
