# Desenvolvimento do MVP — My Desk Book

Minha recomendação é desenvolver o My Desk Book de forma incremental, começando pela estrutura do banco de dados e terminando com o ciclo completo de gerenciamento de leitura.

A ideia é não implementar tudo simultaneamente. Primeiro, construa uma aplicação funcional para cadastrar e organizar livros. Depois, adicione integração com APIs, fichamentos, progresso e estatísticas.

Considerando a proposta, utilizaria:

| Componente | Tecnologia |
|---|---|
| Linguagem | Python 3 |
| Backend | Flask |
| Banco de dados | SQLite |
| ORM | SQLAlchemy |
| Migrações | Flask-Migrate |
| Frontend | HTML, CSS e JavaScript |
| Templates | Jinja2 |
| CSS | Bootstrap ou CSS próprio |
| APIs | Open Library e Google Books |
| Testes | Pytest |
| Controle de versão | Git |
| Interface do banco | Beekeeper Studio |

Não utilizaria React, Vue, Node.js ou uma arquitetura de microsserviços. Para uma aplicação pessoal, Flask com Jinja2 é suficiente e reduz bastante a complexidade.

---

# 1. Preparação do ambiente

Primeiro, crie o diretório do projeto:

```bash
mkdir my-desk-book
cd my-desk-book
```

Inicialize o Git:

```bash
git init
```

Crie o ambiente virtual Python:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Instale as dependências iniciais:

```bash
pip install flask flask-sqlalchemy flask-migrate python-dotenv
pip install requests pillow pytest
```

Salve as dependências:

```bash
pip freeze > requirements.txt
```

### Estrutura inicial

Comece com esta organização:

```text
my-desk-book/
│
├── app/
│   ├── __init__.py
│   ├── config.py
│   │
│   ├── models/
│   │
│   ├── routes/
│   │
│   ├── services/
│   │
│   ├── templates/
│   │
│   └── static/
│       ├── css/
│       ├── js/
│       └── covers/
│
├── migrations/
├── instance/
├── tests/
│
├── .env
├── .gitignore
├── requirements.txt
└── run.py
```

### Responsabilidade dos diretórios

- `models/`: entidades e estrutura do banco.
- `routes/`: endpoints e páginas da aplicação.
- `services/`: regras de negócio e integrações externas.
- `templates/`: páginas HTML.
- `static/`: CSS, JavaScript, imagens e capas.
- `migrations/`: histórico de alterações do banco.
- `instance/`: banco SQLite e arquivos locais de configuração.
- `tests/`: testes automatizados.

Não precisa criar todos os arquivos imediatamente. A estrutura serve como referência para a organização do projeto.

---

# 2. Primeira etapa — Banco de dados e modelos

Comece pelo banco SQLite, separando o catálogo bibliográfico dos registros pessoais de leitura. A especificação completa, com campos e relacionamentos, está em [banco_de_dados.md](./banco_de_dados.md).

O esquema contém 11 tabelas:

| Grupo | Tabelas | Finalidade |
|---|---|---|
| Catálogo | `works`, `editions`, `authors`, `work_authors` | Cadastrar obras, suas edições e autores, sem duplicar os relacionamentos entre eles. |
| Biblioteca pessoal | `library_books`, `reading_logs`, `book_status_history` | Organizar edições na biblioteca e guardar o progresso e o histórico de status. |
| Anotações | `notes`, `tags`, `note_tags` | Registrar notas, citações e reflexões e categorizá-las com etiquetas. |
| Configurações | `settings` | Armazenar preferências pessoais do sistema. |

O ISBN pertence à edição (`editions`), e não à obra. Os registros pessoais usam os status `wishlist`, `reading`, `finished` e `dnf`, e os formatos `physical`, `ebook` e `audiobook`. O esquema também aplica restrições de avaliação e progresso, chaves estrangeiras com exclusão em cascata e índices para consultas comuns. Cada atualização de leitura deve gerar um registro em `reading_logs` e atualizar `library_books.current_page` na mesma transação.

Para criar o banco e todas as tabelas, execute:

```bash
make create-db
```

O arquivo será criado em `instance/my_desk_book.db`. O comando pode ser executado novamente sem apagar dados existentes. Mantenha as chaves estrangeiras habilitadas em cada conexão SQLite. Quando os modelos da aplicação forem implementados, use o Flask-Migrate para versionar as alterações futuras do esquema.

**Resultado esperado da etapa:**

- Banco SQLite criado com as 11 tabelas, relacionamentos, constraints e índices.
- Banco acessível pelo Beekeeper Studio.

Não avance antes de validar os relacionamentos e as operações básicas.

---

# 3. Segunda etapa — CRUD e gerenciamento da estante

Agora implemente o primeiro módulo funcional.

O objetivo é permitir cadastrar, visualizar, editar e excluir livros.

### Funcionalidades

1. Cadastrar livro manualmente.
2. Listar livros cadastrados.
3. Visualizar detalhes de um livro.
4. Editar metadados.
5. Excluir livro.
6. Alterar o estado de leitura.
7. Filtrar livros por estado.
8. Avaliar livros finalizados.

### Organização das páginas

Eu começaria com estas páginas:

| Página | Descrição |
|---|---|
| Dashboard | Visão geral da biblioteca |
| Minha estante | Todos os livros cadastrados |
| Wishlist | Livros desejados |
| Reading | Leituras em andamento |
| Finished | Livros finalizados |
| DNF | Livros abandonados |
| Detalhes do livro | Informações completas de um livro |

### Interface da estante

Os livros podem ser apresentados em cards com:

- Capa.
- Título.
- Autor.
- Estado.
- Progresso, quando estiver em leitura.
- Avaliação, quando finalizado.

Também implemente filtros e ordenação.

**Resultado esperado da etapa:**

Você deverá conseguir utilizar o sistema para organizar sua biblioteca mesmo sem nenhuma integração com APIs externas.

---

# 4. Terceira etapa — Integração com APIs de livros

Com o CRUD funcionando, implemente a busca automática de metadados.

Utilize duas fontes:

1. Open Library — fonte principal.
2. Google Books — fallback.

### 4.1. Open Library

Documentação: [Open Library APIs](https://openlibrary.org/developers/api?utm_source=chatgpt.com)

Permite buscar livros por título, autor e ISBN.

Exemplo de busca:

```text
https://openlibrary.org/search.json?title=The+Hobbit
```

### 4.2. Google Books

Documentação: urlGoogle Books APIhttps://developers.google.com/books/docs/v1/using

Exemplo:

```text
https://www.googleapis.com/books/v1/volumes?q=isbn:9780547928227
```

### 4.3. Fluxo de importação

O funcionamento deverá ser:

```text
Usuário pesquisa livro
        |
        v
Consulta Open Library
        |
        v
Encontrou resultados?
     /       \
   Sim        Não
    |          |
    v          v
Normaliza   Consulta Google Books
    |          |
    |       Encontrou?
    |        /     \
    |      Sim      Não
    |       |        |
    v       v        v
   Exibe resultados
          |
          v
   Usuário seleciona
          |
          v
   Confirma metadados
          |
          v
   Salva no SQLite
```

É importante não cadastrar automaticamente todos os resultados encontrados.

O usuário deve selecionar a edição desejada e confirmar os metadados antes de salvar.

### 4.4. Cache de capas

Quando um livro for importado:

1. Obtenha a URL da capa.
2. Faça o download.
3. Armazene a imagem localmente.
4. Salve o caminho em `cover_path`.
5. Utilize a imagem local na interface.

Exemplo:

```text
app/static/covers/
    book_1.jpg
    book_2.jpg
    book_3.jpg
```

Implemente também uma imagem padrão para livros sem capa.

**Resultado esperado da etapa:**

Buscar um livro por ISBN ou título, selecionar uma edição e importá-la para sua biblioteca sem precisar preencher manualmente todos os campos.

---

# 5. Quarta etapa — Progresso de leitura

Agora implemente o acompanhamento das leituras.

Esse módulo é um dos principais diferenciais do My Desk Book.

### 5.1. Registro de progresso

Na página de detalhes do livro, disponibilize uma opção para atualizar a página atual.

Exemplo:

```text
┌─────────────────────────────────────┐
│ O Hobbit                            │
│ J. R. R. Tolkien                    │
│                                     │
│ Progresso: 120 / 310 páginas        │
│                                     │
│ ████████████░░░░░░░░ 38,7%          │
│                                     │
│ Atualizar progresso                 │
│                                     │
│ Página atual: [ 120 ]               │
│ Observação:  Terminei o capítulo 5  │
│                                     │
│             [Salvar]                │
└─────────────────────────────────────┘
```

Ao salvar, o sistema deverá:

1. Validar o número da página.
2. Criar um novo registro em `reading_logs`.
3. Atualizar o progresso atual do livro.
4. Atualizar a interface.
5. Verificar se o livro atingiu o total de páginas.

### 5.2. Histórico de leitura

Adicione uma seção para visualizar os checkpoints anteriores.

Exemplo:

| Data | Página | Observação |
|---|---:|---|
| 10/12/2026 | 30 | Início da leitura |
| 11/12/2026 | 75 | Primeiro capítulo |
| 12/12/2026 | 120 | Capítulo 5 |

### 5.3. Cálculo do progresso

A fórmula será:

\[
P = \frac{\text{Página atual}}{\text{Total de páginas}}\times 100
\]

Exemplo:

\[
P = \frac{120}{310}\times 100 = 38,71\%
\]

O sistema também deverá calcular a quantidade de páginas avançadas entre checkpoints.

**Resultado esperado da etapa:**

Conseguir iniciar uma leitura, registrar seu progresso várias vezes, consultar o histórico e finalizar o livro.

---

# 6. Quinta etapa — Fichamentos e anotações

Agora implemente o módulo de organização do conhecimento.

A ideia é permitir que você registre informações importantes durante a leitura.

### 6.1. Tipos de anotação

Eu utilizaria três tipos inicialmente:

- **Nota:** observações gerais sobre o conteúdo.
- **Citação:** trechos importantes do livro.
- **Reflexão:** interpretações e pensamentos pessoais.

### 6.2. Campos de uma anotação

```text
Livro
Título
Tipo
Conteúdo
Página
Capítulo
Tags
Data de criação
```

Exemplo:

```text
Livro: O Hobbit

Título: A jornada de Bilbo

Tipo: Reflexão

Página: 45

Capítulo: Um grupo inesperado

Conteúdo:
A jornada de Bilbo representa uma mudança
gradual de comportamento. Inicialmente,
ele demonstra resistência à aventura, mas
passa a desenvolver coragem e autonomia.

Tags:
#personagens
#desenvolvimento
#literatura
```

### 6.3. Funcionalidades

- Criar anotações.
- Editar anotações.
- Excluir anotações.
- Vincular anotações a livros.
- Adicionar múltiplas tags.
- Pesquisar por palavras-chave.
- Filtrar por livro ou tag.

**Resultado esperado da etapa:**

Cada livro poderá funcionar como um pequeno repositório de conhecimento, reunindo citações, observações e reflexões.

---

# 7. Sexta etapa — Dashboard e estatísticas

Com os módulos anteriores funcionando, implemente o painel principal.

Não precisa ser um dashboard complexo. O objetivo é apresentar informações úteis sobre sua biblioteca.

### Indicadores principais

| Indicador | Descrição |
|---|---|
| Total de livros | Quantidade de livros cadastrados |
| Em andamento | Livros com status `reading` |
| Finalizados | Livros com status `finished` |
| Wishlist | Livros desejados |
| Abandonados | Livros com status `dnf` |
| Páginas lidas | Total de páginas avançadas |
| Meta anual | Livros finalizados em relação à meta |

### Gráficos sugeridos

**1. Distribuição da estante**

Gráfico de rosca mostrando:

- Wishlist.
- Reading.
- Finished.
- DNF.

**2. Evolução de leitura**

Gráfico de linhas mostrando a quantidade de páginas avançadas ao longo dos dias.

**3. Livros finalizados por mês**

Gráfico de barras mostrando a quantidade de livros concluídos em cada mês.

**4. Distribuição por autor**

Gráfico mostrando os autores mais presentes na biblioteca.

### Meta anual

Permita configurar uma meta pessoal.

Exemplo:

```text
Meta de leitura: 20 livros

Livros finalizados: 8

Progresso: 40%

████████░░░░░░░░░░░░
```

A meta poderá ser armazenada em uma tabela `settings` ou em uma configuração própria do usuário.

**Resultado esperado da etapa:**

Visualizar estatísticas básicas e acompanhar a evolução das leituras.

---

# 8. Sétima etapa — Exportação e backup

Implemente a portabilidade dos dados.

### 8.1. Exportação JSON

O JSON deverá conter:

```json
{
  "books": [],
  "reading_logs": [],
  "notes": [],
  "tags": [],
  "note_tags": [],
  "book_status_history": []
}
```

Os registros devem preservar seus identificadores e relacionamentos.

### 8.2. Exportação CSV

Disponibilize arquivos separados:

```text
backup/
├── books.csv
├── reading_logs.csv
├── notes.csv
├── tags.csv
└── book_status_history.csv
```

### 8.3. Backup restaurável

Além da exportação, implemente uma opção para gerar um arquivo ZIP contendo:

```text
my-desk-book-backup.zip
│
├── backup.json
│
└── covers/
    ├── book_1.jpg
    ├── book_2.jpg
    └── book_3.jpg
```

O sistema deverá conseguir restaurar esse pacote, reconstruindo os relacionamentos e recuperando as capas.

**Resultado esperado da etapa:**

Conseguir exportar toda a biblioteca, restaurá-la e preservar os dados sem depender de serviços externos.

---

# 9. Oitava etapa — Autenticação e segurança

Como o sistema é inicialmente pessoal, não há necessidade de implementar uma estrutura complexa de usuários.

Caso seja hospedado na internet, implemente:

- Login.
- Logout.
- Senhas armazenadas com hash seguro.
- Sessões protegidas.
- Proteção CSRF.
- Cookies `HttpOnly` e `Secure` em produção.
- Limitação de tentativas de login.

Não implemente cadastro público de usuários ou multi-tenant no MVP.

Se o sistema permanecer exclusivamente na máquina local, a autenticação poderá ser deixada para depois.

---

# 10. Nona etapa — Testes e validação

Antes de considerar o MVP concluído, teste os principais fluxos.

Eu dividiria os testes em quatro grupos.

### Testes de banco de dados

- Criar livro.
- Atualizar livro.
- Excluir livro.
- Registrar progresso.
- Criar fichamento.
- Relacionar notas e tags.
- Verificar integridade referencial.

### Testes de integração

- Consultar Open Library.
- Consultar Google Books.
- Simular indisponibilidade das APIs.
- Testar fallback.
- Testar download de capas.

### Testes de regras de negócio

- Impedir páginas negativas.
- Impedir progresso superior ao total de páginas.
- Validar avaliações.
- Validar transições de estado.
- Calcular percentual corretamente.
- Preservar histórico de progresso.

### Testes de backup

- Exportar JSON.
- Exportar CSV.
- Gerar ZIP.
- Restaurar backup.
- Verificar relacionamentos e arquivos de capa.

---

# 11. Ordem recomendada de implementação

Para não se perder durante o desenvolvimento, sugiro seguir esta sequência:

| Ordem | Implementação | Prioridade |
|---|---|---|
| 1 | Configuração Flask e ambiente | Obrigatória |
| 2 | Configuração SQLite e SQLAlchemy | Obrigatória |
| 3 | Modelagem e migrações | Obrigatória |
| 4 | CRUD de livros | Obrigatória |
| 5 | Interface da estante | Obrigatória |
| 6 | Integração Open Library | Obrigatória |
| 7 | Integração Google Books | Obrigatória |
| 8 | Cache de capas | Obrigatória |
| 9 | Registro de progresso | Obrigatória |
| 10 | Fichamentos e tags | Obrigatória |
| 11 | Dashboard e métricas | Obrigatória |
| 12 | Exportação e backup | Obrigatória |
| 13 | Autenticação | Condicional |
| 14 | Docker Compose | Recomendável |
| 15 | Testes finais | Obrigatória |

---

# 12. O que não implementar agora

Para manter o MVP pequeno, deixaria estas funcionalidades para versões futuras:

| Funcionalidade | Versão futura |
|---|---|
| Integração com Goodreads | v0.2 |
| Importação de Kindle | v0.2 |
| Sincronização em nuvem | v0.3 |
| Recomendações de leitura com IA | v0.3 |
| Estatísticas avançadas | v0.3 |
| Empréstimos de livros | v0.4 |
| Aplicativo mobile | v0.4 |
| Integração com Hardcover | v0.4 |

Um detalhe: como o projeto prevê audiobooks, futuramente será interessante permitir progresso por minutos, além de páginas. No MVP, você pode priorizar livros físicos e e-books.

---

# 13. Como eu começaria na prática

Minha sugestão é dividir o desenvolvimento em entregas pequenas.

**Primeira entrega: Biblioteca funcional**

- Projeto Flask configurado.
- SQLite funcionando.
- Modelos implementados.
- CRUD de livros.
- Estante com filtros.
- Cadastro manual.

**Segunda entrega: Catálogo inteligente**

- Busca na Open Library.
- Fallback para Google Books.
- Importação de metadados.
- Cache de capas.

**Terceira entrega: Experiência de leitura**

- Registro de progresso.
- Histórico de leitura.
- Percentual concluído.
- Finalização de livros.

**Quarta entrega: Organização do conhecimento**

- Fichamentos.
- Citações.
- Tags.
- Pesquisa de anotações.

**Quinta entrega: Estatísticas e manutenção**

- Dashboard.
- Meta anual.
- Exportação JSON/CSV.
- Backup e restauração.
- Testes finais.

## Minha recomendação final

Eu seguiria exatamente essa ordem, sem tentar desenvolver todas as telas simultaneamente.

O primeiro objetivo deve ser conseguir executar este fluxo:

```text
         MY DESK BOOK
               |
               v
       Cadastrar um livro
               |
               v
        Adicionar à estante
               |
               v
         Iniciar leitura
               |
               v
      Registrar checkpoints
               |
               v
        Consultar progresso
               |
               v
        Finalizar leitura
               |
               v
       Avaliar o livro
               |
               v
      Criar fichamentos
               |
               v
       Consultar estatísticas
```

Quando esse fluxo estiver funcionando, você terá a base do My Desk Book pronta.

