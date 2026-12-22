---
name: "My Desk Book — Design System"
description: "Sistema de design editorial e acolhedor para o My Desk Book, focado em leitura pessoal, capas em destaque, legibilidade e organização serena."
---

## Overview

O **My Desk Book** é um espaço pessoal de leitura — uma mesa de estudos digital, simples, limpa e acolhedora, onde as capas dos livros são as protagonistas. A linguagem visual combina a elegância literária da tipografia serifada editorial com superfícies claras em tom sálvia-papel, contraste nítido e geometria precisa de cantos levemente arredondados ("Bookish Square"). A interface evita ruído visual, priorizando hierarquia clara, leitura confortável e ações diretas em português do Brasil.

## Colors

A paleta **Sage Study & Forest** parte de um fundo claro e repousante (`#F9FAF7`) que faz as capas coloridas dos livros se destacarem naturalmente, combinado a um verde-floresta profundo (`#104337`) para ações principais e um âmbar quente (`#8E4E00`) para destaques, avaliações e metas. Cores semânticas de status acompanham sempre rótulos textuais ou ícones.

```yaml
colors:
  success: "#1E6F43"
  on-success: "#FFFFFF"
  success-container: "#D9F2E3"
  on-success-container: "#0F3D24"
  warning: "#9A5B00"
  on-warning: "#FFFFFF"
  warning-container: "#FFF0D6"
  on-warning-container: "#4D2C00"
  info: "#1D5E6B"
  on-info: "#FFFFFF"
  info-container: "#DDF0F4"
  on-info-container: "#0D353E"
  light:
    primary: "#104337"
    on-primary: "#FFFFFF"
    primary-container: "#2B5B4E"
    on-primary-container: "#FFFFFF"
    secondary: "#8E4E00"
    on-secondary: "#FFFFFF"
    secondary-container: "#FFEEE2"
    on-secondary-container: "#4C2700"
    tertiary: "#5B3028"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#FFEDE9"
    on-tertiary-container: "#34100A"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F9FAF7"
    on-background: "#191C1B"
    surface: "#F9FAF7"
    surface-dim: "#D9DAD8"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F3F4F1"
    surface-container: "#EDEEEC"
    surface-container-high: "#E7E8E6"
    surface-container-highest: "#E2E3E0"
    on-surface: "#191C1B"
    surface-variant: "#DCE4E0"
    on-surface-variant: "#404945"
    outline: "#707975"
    outline-variant: "#C0C8C4"
    inverse-surface: "#2E3130"
    inverse-on-surface: "#F0F1EE"
    inverse-primary: "#9FD1C0"
  dark:
    primary: "#9FD1C0"
    on-primary: "#00382C"
    primary-container: "#2B5B4E"
    on-primary-container: "#C8FCEA"
    secondary: "#FFB778"
    on-secondary: "#4C2700"
    secondary-container: "#6C3A00"
    on-secondary-container: "#FFDCC1"
    tertiary: "#F8B7AB"
    on-tertiary: "#4D251D"
    tertiary-container: "#683A32"
    on-tertiary-container: "#FFDAD4"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#111413"
    on-background: "#E2E3E0"
    surface: "#111413"
    surface-dim: "#111413"
    surface-bright: "#373A38"
    surface-container-lowest: "#0C0F0E"
    surface-container-low: "#191C1B"
    surface-container: "#1E201F"
    surface-container-high: "#282B29"
    surface-container-highest: "#333534"
    on-surface: "#E2E3E0"
    surface-variant: "#404945"
    on-surface-variant: "#C0C8C4"
    outline: "#8A938E"
    outline-variant: "#404945"
    inverse-surface: "#E2E3E0"
    inverse-on-surface: "#2E3130"
    inverse-primary: "#37675A"
```

## Typography

A tipografia une o caráter literário de **Instrument Serif** em títulos de página e nomes de seção com a clareza funcional de **Instrument Sans** em textos de interface, formulários e metadados, além de **Source Code Pro** para números tabulares, ISBNs, páginas e registros de data. Níveis acima de `32px` possuem alternativa `-mobile` dedicada.

```yaml
typography:
  display-lg:
    fontFamily: "Instrument Serif"
    fontSize: 40px
    fontWeight: 400
    lineHeight: 46px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Instrument Serif"
    fontSize: 30px
    fontWeight: 400
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Instrument Serif"
    fontSize: 32px
    fontWeight: 400
    lineHeight: 38px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Instrument Serif"
    fontSize: 24px
    fontWeight: 400
    lineHeight: 30px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Instrument Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.1px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.4px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

O layout segue uma grade fluida com barra lateral fixa de `240px` no desktop (`1280px+`) e área principal compacta e organizada (`Compact Desk`), com preenchimento de `24px` no desktop e `16px` no celular (`390px`). No celular, a barra lateral recolhe para um menu superior com gaveta e botão flutuante/em destaque para adicionar livro. A escala de espaçamento usa base `8px` (com meio-passo de `4px` para microajustes).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

A hierarquia visual usa **camadas tonais planas com bordas nítidas de 1px** (`outline-variant`) e sombras mínimas apenas em modais e menus suspensos. Cartões assentam em `surface-container-lowest` (`#FFFFFF`) sobre o fundo `surface` (`#F9FAF7`), criando separação limpa sem peso visual. Capas de livros recebem uma sombra sutil de objeto físico para destacar sua tridimensionalidade na estante.

## Shapes

O estilo **Bookish Square** adota cantos levemente arredondados (`4px` como padrão para cartões, botões, campos de texto e capas de livros) e pílulas (`9999px`) exclusivamente para etiquetas de status, tags e barras de progresso.

```yaml
rounded:
  sm: 4px
  DEFAULT: 4px
  md: 6px
  lg: 8px
  full: 9999px
```

## Motion & Micro-interaction

As transições são rápidas, táteis e discretas, respeitando `prefers-reduced-motion`. Estados de hover e foco respondem em `120ms`, enquanto painéis e modais entram com desaceleração suave em `220ms`. Apenas `transform`, `opacity` e cores são animados.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tom de voz:** Acolhedor, sereno e direto — como um caderno pessoal bem cuidado. Evita jargões técnicos ou entusiasmo artificial.
- **Capitalização:** Sentence case em títulos, botões, menus e etiquetas ("Adicionar livro", "Continuar lendo", "Meta anual").
- **Terminologia:** Usar sempre "Minha biblioteca", "Lendo", "Quero ler", "Finalizados", "Abandonados", "Anotações" e "Configurações".
- **Botões de ação:** Verbos claros que indicam o resultado ("Adicionar livro", "Atualizar progresso", "Salvar anotação").
- **Estados vazios e erros:** Mensagens curtas explicando o que aconteceu e oferecendo a próxima ação ("Nenhum livro encontrado para essa busca. Tente outro título ou cadastre manualmente.").
- **Números e datas:** Formato brasileiro (`dd/mm/aaaa`, `248 páginas`, `68%`), sempre com `tabular-nums`.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
