# Portfólio de Chrystian Melo

Portfólio estático bilíngue publicado em [chrystianmelo.github.io](https://chrystianmelo.github.io).

## Arquitetura

O site é gerado com Python e Jinja2. O navegador recebe somente HTML, CSS e JavaScript puros.

```text
templates/       Templates Jinja compartilhados
locales/         Textos traduzíveis (en e pt-BR)
data/site.json   Nomes, links, datas e outros dados invariáveis
build.py         Gerador das páginas estáticas
scripts/         Validação do resultado do build
dist/            Saída gerada (ignorada pelo Git)
```

Os estilos, scripts, imagens e certificados são copiados uma única vez para `dist/` e compartilhados pelas duas versões.

Rotas publicadas:

- `/` e `/events.html` em inglês;
- `/pt-br/` e `/pt-br/events.html` em português brasileiro.

## Build local

Requisitos: Python 3.10 ou mais recente.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python build.py
python scripts/validate_site.py dist --allow-missing-cv
python -m http.server 8000 --directory dist
```

Acesse `http://localhost:8000`. A opção `--allow-missing-cv` é útil quando o PDF ainda não foi compilado localmente. Para validar também o link do CV, gere os PDFs em `documents/`, execute o build novamente e remova essa opção:

```powershell
latexmk -pdf -cd documents/cv-en.tex
latexmk -pdf -cd documents/cv-pt-br.tex
python build.py
python scripts/validate_site.py dist
```

## Atualizar traduções

Edite `locales/en.json` e `locales/pt-BR.json`, preservando a mesma estrutura de chaves e listas. O build falha se os catálogos tiverem estruturas diferentes ou se os IDs de experiências, projetos, formações e certificados não corresponderem a `data/site.json`.

Textos que aparecem para o visitante, inclusive metadados e atributos de acessibilidade, devem ficar nos arquivos de locale. Nomes próprios, URLs, tecnologias, datas e nomes de arquivos compartilhados ficam em `data/site.json`.

## Adicionar um idioma

1. Copie `locales/en.json`, traduza todos os valores e mantenha as chaves.
2. Adicione o código e o rótulo do idioma a `languages` em `data/site.json`.
3. Registre o locale em `LOCALE_FILES`, `PAGE_PATHS` e `ROUTES` no `build.py`.
4. Atualize a normalização em `language-redirect.js` se o novo idioma participar da detecção automática.
5. Acrescente as novas rotas esperadas a `scripts/validate_site.py`.
6. Execute o build e a validação local. O seletor, as tags `hreflang` e o sitemap são gerados a partir da lista de idiomas.

## Deploy

O workflow `.github/workflows/build-latex.yml` compila os documentos LaTeX, instala o Jinja2, gera e valida `dist/`, publica os PDFs em uma release e envia o artefato final ao GitHub Pages. Pull requests executam o mesmo build e validação, mas não publicam o site.
