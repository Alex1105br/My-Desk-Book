# 1. Visão geral do banco de dados

As tabelas serão:

| Tabela | Responsabilidade |
|---|---|
| `works` | Armazenar as obras literárias. |
| `editions` | Armazenar as edições de cada obra. |
| `authors` | Cadastrar autores. |
| `work_authors` | Relacionar obras e autores. |
| `library_books` | Armazenar os livros adicionados à biblioteca pessoal. |
| `reading_logs` | Registrar o histórico de progresso das leituras. |
| `notes` | Armazenar fichamentos, citações e reflexões. |
| `tags` | Armazenar etiquetas para categorizar anotações. |
| `note_tags` | Relacionar anotações e etiquetas. |
| `book_status_history` | Registrar alterações de status dos livros. |
| `settings` | Armazenar configurações pessoais do sistema. |

**Correção da contagem:** são 11 tabelas, não 10.

# 2. Descrição das tabelas

## 2.1. `works` — Obras

Armazena informações gerais sobre uma obra literária, independentemente da edição.

Por exemplo, *O Hobbit* é uma obra. Ela pode ter edições publicadas por editoras diferentes, em anos diferentes e com quantidades de páginas distintas.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador da obra. |
| `title` | TEXT | NOT NULL | Título da obra. |
| `subtitle` | TEXT | NULL | Subtítulo. |
| `description` | TEXT | NULL | Descrição ou sinopse. |
| `created_at` | DATETIME | NOT NULL | Data de cadastro. |
| `updated_at` | DATETIME | NOT NULL | Data da última atualização. |

**Relacionamentos:**
- Uma obra pode possuir várias edições.
- Uma obra pode possuir vários autores.

---

## 2.2. `editions` — Edições

Armazena informações específicas de cada edição de uma obra.

Por exemplo, uma edição de *O Hobbit* publicada pela HarperCollins pode ter 336 páginas, enquanto outra edição pode ter 320.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador da edição. |
| `work_id` | INTEGER | FK, NOT NULL | Obra à qual pertence. |
| `isbn_13` | TEXT | UNIQUE, NULL | ISBN-13 da edição. |
| `publisher` | TEXT | NULL | Editora. |
| `published_date` | TEXT | NULL | Data de publicação. |
| `page_count` | INTEGER | NULL | Quantidade de páginas. |
| `language` | TEXT | NULL | Idioma da edição. |
| `cover_path` | TEXT | NULL | Caminho local da capa. |
| `created_at` | DATETIME | NOT NULL | Data de cadastro. |

**Relacionamentos:**
- Cada edição pertence a uma obra.
- Uma edição pode estar associada a registros na biblioteca pessoal.

**Observação:** o ISBN identifica uma edição específica. Portanto, ele deve ficar nesta tabela, e não em `works`.

---

## 2.3. `authors` — Autores

Armazena os autores cadastrados no sistema.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador do autor. |
| `name` | TEXT | NOT NULL | Nome do autor. |

Exemplo:

| id | name |
|---|---|
| 1 | J. R. R. Tolkien |
| 2 | George Orwell |
| 3 | Machado de Assis |

**Relacionamentos:**
- Um autor pode escrever várias obras.
- Uma obra pode possuir vários autores.

---

## 2.4. `work_authors` — Relacionamento entre obras e autores

Essa tabela resolve o relacionamento muitos-para-muitos entre `works` e `authors`.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `work_id` | INTEGER | PK, FK | Identificador da obra. |
| `author_id` | INTEGER | PK, FK | Identificador do autor. |

A chave primária é composta por:

```sql
PRIMARY KEY (work_id, author_id)
```

Exemplo:

| work_id | author_id |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 1 |
| 4 | 2 |

Assim, uma obra pode ter vários autores sem precisar armazenar os nomes em uma única coluna.

---

## 2.5. `library_books` — Biblioteca pessoal

Essa é uma das tabelas centrais do sistema.

Ela representa um registro pessoal de uma edição adicionada à biblioteca.

Enquanto `works` e `editions` armazenam informações bibliográficas, `library_books` armazena informações relacionadas à organização e à experiência pessoal de leitura.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador do registro. |
| `edition_id` | INTEGER | FK, NOT NULL | Edição associada. |
| `format` | TEXT | NOT NULL | Formato do livro. |
| `status` | TEXT | NOT NULL | Estado atual na biblioteca. |
| `rating` | INTEGER | NULL | Avaliação de 1 a 5. |
| `priority` | INTEGER | NULL | Prioridade na wishlist. |
| `reference_price` | REAL | NULL | Preço de referência. |
| `current_page` | INTEGER | NOT NULL, DEFAULT 0 | Página atual. |
| `started_at` | DATETIME | NULL | Data de início da leitura. |
| `finished_at` | DATETIME | NULL | Data de conclusão. |
| `created_at` | DATETIME | NOT NULL | Data de adição à biblioteca. |
| `updated_at` | DATETIME | NOT NULL | Última atualização. |

### Valores permitidos

**`format`:**

- `physical`
- `ebook`
- `audiobook`

**`status`:**

- `wishlist`
- `reading`
- `finished`
- `dnf`

**Regras importantes:**
- `rating` deve aceitar somente valores de 1 a 5 ou NULL.
- `current_page` não pode ser negativo.
- Quando `page_count` estiver disponível, o progresso não pode ultrapassá-lo.
- `finished_at` deve ser preenchido quando o livro for marcado como concluído.
- `started_at` deve ser preenchido quando a leitura começar.

**Relacionamentos:**
- Cada registro pertence a uma edição.
- Um registro pode possuir vários logs de leitura.
- Um registro pode possuir várias anotações.
- Um registro pode possuir várias alterações de status.

**Observação sobre exemplares:** se futuramente você quiser cadastrar dois exemplares físicos da mesma edição, poderá permitir múltiplos registros associados à mesma `edition_id`. Para o MVP, você pode evitar duplicações na interface.

---

## 2.6. `reading_logs` — Histórico de progresso

Armazena os registros de progresso de leitura.

Em vez de simplesmente atualizar a página atual e perder o histórico, cada atualização cria um novo registro.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador do registro. |
| `library_book_id` | INTEGER | FK, NOT NULL | Livro da biblioteca relacionado. |
| `page` | INTEGER | NOT NULL | Página alcançada. |
| `logged_at` | DATETIME | NOT NULL | Data e hora do registro. |
| `note` | TEXT | NULL | Observação opcional. |

Exemplo:

| id | library_book_id | page | logged_at |
|---|---|---|---|
| 1 | 5 | 30 | 2026-12-01 |
| 2 | 5 | 75 | 2026-12-02 |
| 3 | 5 | 120 | 2026-12-03 |
| 4 | 5 | 180 | 2026-12-04 |

Com esses registros, o sistema pode calcular:
- Progresso atual.
- Páginas lidas por dia.
- Ritmo médio de leitura.
- Evolução do progresso ao longo do tempo.

**Regra:** ao adicionar um log, atualizar `library_books.current_page` na mesma transação.

---

## 2.7. `notes` — Fichamentos e anotações

Armazena anotações, citações e reflexões relacionadas aos livros.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador da anotação. |
| `library_book_id` | INTEGER | FK, NOT NULL | Livro relacionado. |
| `title` | TEXT | NULL | Título da anotação. |
| `content` | TEXT | NOT NULL | Conteúdo da anotação. |
| `page` | INTEGER | NULL | Página relacionada. |
| `chapter` | TEXT | NULL | Capítulo relacionado. |
| `type` | TEXT | NOT NULL | Tipo da anotação. |
| `created_at` | DATETIME | NOT NULL | Data de criação. |
| `updated_at` | DATETIME | NOT NULL | Última atualização. |

**Valores permitidos para `type`:**
- `note`: anotação geral.
- `quote`: citação do livro.
- `reflection`: reflexão pessoal.

Exemplo:

| id | library_book_id | title | type | page |
|---|---|---|---|---|
| 1 | 5 | Uma ideia interessante | note | 30 |
| 2 | 5 | Trecho importante | quote | 75 |
| 3 | 5 | Reflexão sobre o capítulo | reflection | 120 |

---

## 2.8. `tags` — Etiquetas

Armazena etiquetas que podem ser utilizadas para categorizar as anotações.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador da etiqueta. |
| `name` | TEXT | NOT NULL, UNIQUE | Nome da etiqueta. |
| `color` | TEXT | NULL | Cor em hexadecimal. |

Exemplo:

| id | name | color |
|---|---|---|
| 1 | Filosofia | #9B59B6 |
| 2 | Tecnologia | #3498DB |
| 3 | Importante | #E74C3C |
| 4 | Personagens | #2ECC71 |

Uma mesma etiqueta pode ser utilizada em várias anotações.

---

## 2.9. `note_tags` — Relacionamento entre anotações e etiquetas

Tabela intermediária para implementar o relacionamento muitos-para-muitos entre `notes` e `tags`.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `note_id` | INTEGER | PK, FK | Identificador da anotação. |
| `tag_id` | INTEGER | PK, FK | Identificador da etiqueta. |

Chave primária composta:

```sql
PRIMARY KEY (note_id, tag_id)
```

Exemplo:

| note_id | tag_id |
|---|---|
| 1 | 1 |
| 1 | 3 |
| 2 | 3 |
| 3 | 1 |
| 3 | 4 |

A anotação 1, por exemplo, possui as etiquetas Filosofia e Importante.

---

## 2.10. `book_status_history` — Histórico de status

Armazena todas as alterações de status de um livro na biblioteca.

Isso permite acompanhar a trajetória de cada registro.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador do histórico. |
| `library_book_id` | INTEGER | FK, NOT NULL | Livro relacionado. |
| `previous_status` | TEXT | NULL | Status anterior. |
| `new_status` | TEXT | NOT NULL | Novo status. |
| `changed_at` | DATETIME | NOT NULL | Data da alteração. |

Exemplo:

| id | library_book_id | previous_status | new_status | changed_at |
|---|---|---|---|---|
| 1 | 5 | NULL | wishlist | 2026-11-20 |
| 2 | 5 | wishlist | reading | 2026-12-01 |
| 3 | 5 | reading | finished | 2026-12-15 |

Com isso, você poderá identificar:
- Quando um livro foi adicionado à wishlist.
- Quando a leitura começou.
- Quando foi concluída.
- Quando foi abandonada ou retomada.

O primeiro registro pode ter `previous_status = NULL`.

---

## 2.11. `settings` — Configurações

Armazena configurações pessoais do sistema.

| Campo | Tipo | Restrições | Descrição |
|---|---|---|---|
| `id` | INTEGER | PK | Identificador. |
| `key` | TEXT | NOT NULL, UNIQUE | Nome da configuração. |
| `value` | TEXT | NOT NULL | Valor da configuração. |
| `updated_at` | DATETIME | NOT NULL | Última atualização. |

Exemplo:

| id | key | value |
|---|---|---|
| 1 | yearly_reading_goal | 20 |
| 2 | default_book_format | physical |
| 3 | theme | dark |

Essa estrutura permite adicionar novas configurações sem precisar alterar o esquema do banco.

# 3. Diagrama de relacionamentos

A estrutura completa pode ser representada assim:

```text
                       ┌──────────────┐
                       │    works     │
                       └──────┬───────┘
                              │
                 ┌────────────┴────────────┐
                 │                         │
          ┌──────▼───────┐         ┌───────▼──────┐
          │   editions   │         │ work_authors │
          └──────┬───────┘         └───────┬──────┘
                 │                         │
          ┌──────▼───────┐          ┌──────▼──────┐
          │ library_books│          │   authors   │
          └──────┬───────┘          └─────────────┘
                 │
       ┌─────────┼───────────────┐
       │         │               │
┌──────▼─────┐ ┌─▼────────┐ ┌────▼────────────────┐
│reading_logs│ │  notes   │ │ book_status_history │
└────────────┘ └────┬─────┘ └─────────────────────┘
                    │
               ┌────▼─────┐
               │ note_tags│
               └────┬─────┘
                    │
               ┌────▼─────┐
               │   tags   │
               └──────────┘

               ┌──────────┐
               │ settings │
               └──────────┘
```

# 4. Regras de integridade e exclusão

Algumas regras são importantes para evitar inconsistências.

| Operação | Comportamento |
|---|---|
| Excluir uma obra | Excluir suas edições e os registros pessoais associados, se essa for a política adotada. |
| Excluir uma edição | Excluir os registros da biblioteca associados e seus dados dependentes. |
| Excluir um livro da biblioteca | Excluir seus logs, anotações e histórico de status. |
| Excluir uma anotação | Excluir seus relacionamentos em `note_tags`. |
| Excluir uma etiqueta | Excluir seus relacionamentos em `note_tags`, preservando as anotações. |
| Excluir um autor | Remover seus relacionamentos em `work_authors`, preservando a obra. |

Para o SQLite, lembre-se de habilitar as chaves estrangeiras:

```sql
PRAGMA foreign_keys = ON;
```

No SQLAlchemy, isso deve ser configurado na conexão para que seja aplicado automaticamente.

# 5. Índices recomendados

Para facilitar as consultas mais comuns:

| Índice | Tabela | Coluna(s) |
|---|---|---|
| `idx_editions_work` | editions | work_id |
| `idx_editions_isbn` | editions | isbn_13 |
| `idx_books_status` | library_books | status |
| `idx_books_edition` | library_books | edition_id |
| `idx_books_format` | library_books | format |
| `idx_reading_logs_book_date` | reading_logs | library_book_id, logged_at |
| `idx_notes_book` | notes | library_book_id |
| `idx_notes_type` | notes | type |
| `idx_note_tags_tag` | note_tags | tag_id |
| `idx_status_history_book` | book_status_history | library_book_id, changed_at |

O ISBN também deve possuir uma restrição `UNIQUE`, permitindo vários valores `NULL` no SQLite.

# 6. O que implementar primeiro?

Apesar de termos 11 tabelas, não é necessário implementar todas de uma vez.

Minha sugestão de ordem:

| Etapa | Tabelas | Objetivo |
|---|---|---|
| 1 | `works`, `editions`, `authors`, `work_authors` | Criar o catálogo bibliográfico. |
| 2 | `library_books` | Implementar a biblioteca pessoal e os status. |
| 3 | `reading_logs` | Implementar o acompanhamento de leitura. |
| 4 | `notes`, `tags`, `note_tags` | Implementar fichamentos e citações. |
| 5 | `book_status_history` | Registrar mudanças de status. |
| 6 | `settings` | Implementar configurações pessoais. |

**Minha recomendação final:** mantenha essa estrutura como modelo inicial do banco de dados. Ela possui uma separação clara entre catálogo bibliográfico e biblioteca pessoal, evita a duplicação de autores e metadados e permite adicionar funcionalidades futuramente sem precisar reformular toda a estrutura.