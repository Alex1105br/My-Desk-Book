# Estrutura atual do projeto

O My Desk Book é uma aplicação web em Python com Flask, páginas renderizadas
por Jinja2 e persistência em SQLite. A estrutura abaixo representa os
componentes do projeto; arquivos locais de ambiente, cache e dados gerados
podem variar entre instalações.

## Árvore de diretórios

```text
My-Desk-Book/
├── app/
│   ├── __init__.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── books.py
│   │   ├── home.py
│   │   └── notes.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── book_catalog.py
│   │   ├── books.py
│   │   ├── notes.py
│   │   ├── preferences.py
│   │   └── statistics.py
│   ├── static/
│   │   ├── covers/
│   │   │   └── no-cover.svg
│   │   ├── css/
│   │   │   ├── books.css
│   │   │   ├── home.css
│   │   │   ├── modern.css
│   │   │   ├── settings.css
│   │   │   └── theme.css
│   │   ├── images/
│   │   │   └── MyDeskBook_logo.png
│   │   └── js/
│   │       ├── home.js
│   │       └── settings.js
│   └── templates/
│       ├── _sidebar.html
│       ├── home.html
│       ├── settings.html
│       ├── statistics.html
│       ├── books/
│       │   ├── base.html
│       │   ├── detail.html
│       │   ├── editions.html
│       │   ├── form.html
│       │   ├── index.html
│       │   └── search.html
│       └── notes/
│           ├── form.html
│           └── index.html
├── Descricao/
│   ├── banco_de_dados.md
│   ├── estrutura_atual_do_projeto.md
│   ├── mvp.md
│   └── designs/
├── images/
│   └── MyDeskBook_logo.png
├── instance/
│   └── my_desk_book.db
├── migrations/
├── scripts/
│   └── create_database.py
├── tests/
│   ├── test_book_catalog.py
│   ├── test_books.py
│   ├── test_home.py
│   ├── test_notes.py
│   ├── test_settings.py
│   └── test_statistics.py
├── Makefile
├── README.md
└── requirements.txt
```

Arquivos como `__pycache__`, `.pytest_cache`, `.venv` e as capas baixadas são
locais ou gerados durante a execução e, por isso, não aparecem na árvore
principal.

## Aplicação (`app/`)

- **`app/__init__.py`** cria a aplicação Flask, configura o caminho do banco,
  lê a chave opcional do Google Books e registra os blueprints. Também
  disponibiliza dados de navegação e preferências de tema aos templates.
- **`app/routes/`** contém as rotas HTTP e a coordenação entre formulários,
  serviços e páginas:
  - `home.py`: dashboard, estatísticas, meta anual e configurações de tema.
  - `books.py`: biblioteca, detalhes, progresso, busca/importação e operações
    de livros.
  - `notes.py`: listagem, filtros e operações de anotações.
- **`app/services/`** concentra operações de dados e regras da aplicação:
  - `books.py`: cadastro e consulta de livros, progresso, status e histórico.
  - `book_catalog.py`: integração com Open Library e Google Books e cache
    local de capas.
  - `notes.py`: anotações, busca e etiquetas.
  - `preferences.py`: paletas, modos claro/noturno e persistência do tema.
  - `statistics.py`: agregações e dados para a página de estatísticas.
- **`app/templates/`** contém páginas Jinja2 e fragmentos compartilhados.
  Os subdiretórios `books/` e `notes/` agrupam as páginas dessas áreas.
  A Home apresenta livros em andamento, atividade recente, progresso de
  leitura, meta anual e distribuição por status. Não há busca global, cards
  de indicadores no topo ou botão de adicionar livro nessa página; o fluxo de
  cadastro é acessado por **Adicionar livro** na navegação. As buscas ficam
  dentro das páginas que oferecem esse recurso.
- **`app/static/`** guarda CSS, JavaScript e imagens servidas pela aplicação.
  `theme.css` define os tokens de tema, `modern.css` reúne ajustes visuais
  compartilhados e `settings.js` atualiza as prévias de paletas na página de
  configurações. Capas baixadas são guardadas em `static/covers/`, junto da
  imagem substituta `no-cover.svg`.

## Banco e inicialização

O banco SQLite de execução fica em `instance/my_desk_book.db`. O script
`scripts/create_database.py` cria as tabelas, índices, restrições e triggers
do esquema sem apagar os dados existentes. As rotas e serviços atuais usam
conexões SQLite diretamente.

`migrations/` existe como diretório de suporte, mas não contém arquivos de
migração no estado atual. Embora Flask-Migrate e SQLAlchemy estejam listados
em `requirements.txt`, o código de persistência atual não usa modelos ORM.

## Documentação e recursos visuais

- `README.md`: instalação, execução, funcionalidades e testes.
- `Descricao/banco_de_dados.md`: descrição das tabelas e relacionamentos.
- `Descricao/mvp.md`: escopo e etapas planejadas para o produto.
- `Descricao/designs/`: referências de design da interface.
- `images/` e `app/static/images/`: cópias da logo; a imagem em `static` é a
  utilizada pela interface.

## Testes e comandos

`tests/` contém testes de catálogo, livros, dashboard, anotações,
configurações de tema e estatísticas. Os comandos principais, executados na
raiz do projeto, são:

```bash
make create-db  # cria as tabelas SQLite que ainda não existem
make run        # prepara o banco e inicia o servidor Flask de desenvolvimento
make test       # executa a suíte Pytest
```

O diretório `instance/` contém dados locais da aplicação; o diretório
`.venv/`, quando presente, contém o ambiente virtual de Python e não faz parte
do código-fonte.
