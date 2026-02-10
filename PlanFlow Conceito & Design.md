# 📐 PLANFLOW — Documento de Conceito & Design Completo
---

## 1. Visão do Produto
**Nome:** PlanFlow
**Tagline:** "A tua vida. Um só lugar."
**Conceito:** Uma planner all-in-one que unifica tarefas, calendário, hábitos e foco numa experiência visualmente limpa, rápida e intuitiva — sem IA, sem complexidade.

### Público-Alvo
| Persona | Idade | Necessidade | Frustração Atual |
|---|---|---|---|
| **Estudante Universitário** | 18-25 | Organizar aulas, trabalhos, hábitos | Usa 3-4 apps diferentes |
| **Profissional Remoto** | 25-40 | Time blocking, foco, gestão de projetos | Apps caras ou demasiado complexas |
| **Empreendedor** | 28-45 | Visão 360° do dia, semana, mês | Notion é poderoso mas lento e confuso |
| **Pessoa "Organizada"** | 20-50 | Hábitos, objetivos, revisões semanais | Apps gratuitas são demasiado limitadas |

### Proposta de Valor Única
A PlanFlow combina a **beleza visual do Structured**, a **profundidade funcional do TickTick**, e a **simplicidade de onboarding do Sunsama** — tudo numa app web-first, offline-first, ao preço mais competitivo do mercado.[^1][^2][^3]

***

## 2. Princípios de Design
Estes são os **7 mandamentos** que guiam cada decisão de design da PlanFlow:[^4][^5]

### 1. "Menos é Mais, Mas Completo"
Cada ecrã mostra **apenas o necessário** para a ação atual. Funcionalidades existem, mas revelam-se progressivamente — nunca sobrecarregam.

### 2. "Valor em 60 Segundos"
O utilizador cria a primeira tarefa e vê-a no calendário em menos de 1 minuto após o registo. O onboarding é ação, não tutorial.[^4]

### 3. "Bonito por Defeito"
A app é visualmente atraente sem o utilizador configurar nada. Cores, espaçamentos e tipografia criam uma experiência premium desde o primeiro momento.[^5]

### 4. "Offline-First"
Tudo funciona sem internet. Os dados são guardados localmente e sincronizados quando há conexão. O utilizador nunca vê um spinner de "A carregar..."

### 5. "Uma App, Não Cinco"
Tarefas, calendário, hábitos, foco e notas vivem no mesmo ecossistema. Uma tarefa pode tornar-se um bloco no calendário, ligar-se a um hábito, e ser trabalhada com o Pomodoro — tudo sem sair da app.

### 6. "Thumb-Friendly"
Em mobile, todos os botões de ação primária estão ao alcance do polegar. A navegação principal está no fundo do ecrã.[^4]

### 7. "Sem Surpresas"
Interface previsível e familiar. Padrões de navegação que o utilizador já conhece de outras apps. A inovação está na integração, não na curva de aprendizagem.[^4]

***

## 3. Arquitetura de Informação
### Mapa de Ecrãs Completo
![](https://ppl-ai-code-interpreter-files.s3.amazonaws.com/web/direct-files/08f0cb3be5b5d598096e9a4d42199379/81047eb7-a441-4652-af5f-a0874f4f1864/1ac8f344.png?AWSAccessKeyId=ASIA2F3EMEYE5FACM3H2&Signature=aVAc60Q8Z3FursL7hB7Gv%2BVuOrA%3D&x-amz-security-token=IQoJb3JpZ2luX2VjEN7%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FwEaCXVzLWVhc3QtMSJHMEUCIQC%2FZ4s9jQyERgFYbMqrWaUJ8p2Z4Skn2bs%2B3Xm5AaRWyAIgMI%2BG81iys8PLJJQAxx8FXopyB3QolcRJqyBzf%2BLcXOUq%2FAQIpv%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FARABGgw2OTk3NTMzMDk3MDUiDBJrx8v48x0NjtHm6CrQBEkCRE%2B7qZkMHwFn%2FTofEz9XP7OuY3%2BBna2OQ2EifzllX%2BEVkyOToLWzqWLWbYm4srG09v8CQYrSoCyFDSsewY6CJu3aDuB8E47K8ylgaf454PSi6FTkE5vWn%2FvCBa2mcmW8fXc9UeypJL89TFGaUTi9pTw0A2QeU%2BpYSsDOKbPKhVKqqrrskBpQtbT14tTnrlRSNYxctyfjoHKjSExQxnLzwxDN0tD52jCT9r8M5YLxdVJ2%2F0KQjgnk98F4sB1CtMUp3HJNjihfQq0RjcC1B0IX8m9w%2FTzGVwAkjkREtVhfo0aFFPiXWredgVrfAcvf3iemFlt7vYq6wnrQUQok7Ak1ExlRizt1z5J4mblyAMCqGuIMlpWG7B6YkkalCAw%2BvSy4CifUdYAP2ZOOIgQcK97iHqIPRcRF4n%2BX%2FXyH4FZ5IJC42FGr0%2Bqb8exO762Igk%2Fd7LSse5RcjCx0a3d6iNAtuZnc4Q8cpOG2oBYZ963W1WLycTtzKpzMYTHZQB2bP%2FMm5p93xSjOkrr%2FkCgCsCNo8tM4NNAQC4sxzw3NKqhOyG3z318f6ieq%2FkyeB4i%2Bq6Q9n3dj47w8ADYCTsJUXsRcArqKDVpWPewMgi1qs1ph1eVzzNW4ErWmovjxLjldbrmW3Q9BEkYtLm2ggBWHIjzzb%2Fpx3gN1etb4gwivWavh2fSKz37xo6jyrIAVTySylf4liO4YJz8W%2B6aWiAbp9%2FnLNkTNwchyW5NbzihKKKqHrXHzG9WIOahp6DFVf1YGaRW9ABl4Kjr%2FLEARR8qVJGwws9uszAY6mAHBcYZrw2poGagswjNx%2FQGqoXDPwGQ44HKf78Yno8dy68G1NKrPNXzytAbPYZ0ELGaBCqG6LOmOzFf%2Fm9ws5KqORkxIfjtwMRj%2F158KEAfQF26TOsHQVd8pSX1ZN1zos7yqYM9Y3rddENwjuT3wWOyQYxfHPeo883c%2BhJUQCK49NONAWArs6C6F1VK7zEbjKVdkj3B90ZdH%2Fw%3D%3D&Expires=1770733231)
Mapa de ecrãs e arquitetura de informação da PlanFlow

### Navegação Principal (Bottom Tab Bar)
A app tem **5 tabs** principais, acessíveis em qualquer momento:

| Tab | Ícone | Ecrã Principal | Ações Rápidas |
|---|---|---|---|
| **Tarefas** | ☑️ | Lista de tarefas do dia | + Adicionar tarefa |
| **Calendário** | 📅 | Vista semanal | Arrastar para time block |
| **Hábitos** | 🎯 | Grid de hábitos do dia | Tap para marcar completo |
| **Foco** | ⏱️ | Timer Pomodoro | Play/Pause |
| **Dashboard** | 📊 | Widgets personalizáveis | Configurar widgets |

### Hierarquia de Navegação
```
App
├── Login / Registo (apenas 1x)
├── Onboarding (3 passos, apenas 1x)
│
├── [Tab] Tarefas
│   ├── Vista Lista (default)
│   ├── Vista Kanban (swipe ou toggle)
│   ├── Vista Timeline (swipe ou toggle)
│   ├── Modal: Adicionar/Editar Tarefa
│   └── Detalhe de Tarefa (tap na tarefa)
│
├── [Tab] Calendário
│   ├── Vista Dia
│   ├── Vista Semana (default)
│   ├── Vista Mês (Pro)
│   └── Modal: Criar Evento / Time Block
│
├── [Tab] Hábitos
│   ├── Grid Diário (default)
│   ├── Streak Calendar (anual)
│   ├── Gráficos de Progresso (Pro)
│   └── Modal: Adicionar/Editar Hábito
│
├── [Tab] Foco
│   ├── Timer Pomodoro (default)
│   ├── Selector de Tarefa para Foco
│   ├── Sons Ambiente
│   └── Estatísticas de Foco (Pro)
│
├── [Tab] Dashboard
│   ├── Widgets Grid (personalizável)
│   ├── Revisão Semanal (Pro)
│   └── Quick Notes / Inbox
│
└── [Sidebar / Menu]
    ├── Perfil & Conta
    ├── Definições (tema, notificações, sync)
    ├── Projetos / Listas
    ├── Upgrade para Pro
    └── Ajuda & Feedback
```

***

## 4. Design System
### 4.1 Paleta de Cores
![](https://ppl-ai-code-interpreter-files.s3.amazonaws.com/web/direct-files/08f0cb3be5b5d598096e9a4d42199379/81047eb7-a441-4652-af5f-a0874f4f1864/c9580347.png?AWSAccessKeyId=ASIA2F3EMEYE5FACM3H2&Signature=CPhFyJ1QdReVfWZyxdhCGAn9k4s%3D&x-amz-security-token=IQoJb3JpZ2luX2VjEN7%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FwEaCXVzLWVhc3QtMSJHMEUCIQC%2FZ4s9jQyERgFYbMqrWaUJ8p2Z4Skn2bs%2B3Xm5AaRWyAIgMI%2BG81iys8PLJJQAxx8FXopyB3QolcRJqyBzf%2BLcXOUq%2FAQIpv%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FARABGgw2OTk3NTMzMDk3MDUiDBJrx8v48x0NjtHm6CrQBEkCRE%2B7qZkMHwFn%2FTofEz9XP7OuY3%2BBna2OQ2EifzllX%2BEVkyOToLWzqWLWbYm4srG09v8CQYrSoCyFDSsewY6CJu3aDuB8E47K8ylgaf454PSi6FTkE5vWn%2FvCBa2mcmW8fXc9UeypJL89TFGaUTi9pTw0A2QeU%2BpYSsDOKbPKhVKqqrrskBpQtbT14tTnrlRSNYxctyfjoHKjSExQxnLzwxDN0tD52jCT9r8M5YLxdVJ2%2F0KQjgnk98F4sB1CtMUp3HJNjihfQq0RjcC1B0IX8m9w%2FTzGVwAkjkREtVhfo0aFFPiXWredgVrfAcvf3iemFlt7vYq6wnrQUQok7Ak1ExlRizt1z5J4mblyAMCqGuIMlpWG7B6YkkalCAw%2BvSy4CifUdYAP2ZOOIgQcK97iHqIPRcRF4n%2BX%2FXyH4FZ5IJC42FGr0%2Bqb8exO762Igk%2Fd7LSse5RcjCx0a3d6iNAtuZnc4Q8cpOG2oBYZ963W1WLycTtzKpzMYTHZQB2bP%2FMm5p93xSjOkrr%2FkCgCsCNo8tM4NNAQC4sxzw3NKqhOyG3z318f6ieq%2FkyeB4i%2Bq6Q9n3dj47w8ADYCTsJUXsRcArqKDVpWPewMgi1qs1ph1eVzzNW4ErWmovjxLjldbrmW3Q9BEkYtLm2ggBWHIjzzb%2Fpx3gN1etb4gwivWavh2fSKz37xo6jyrIAVTySylf4liO4YJz8W%2B6aWiAbp9%2FnLNkTNwchyW5NbzihKKKqHrXHzG9WIOahp6DFVf1YGaRW9ABl4Kjr%2FLEARR8qVJGwws9uszAY6mAHBcYZrw2poGagswjNx%2FQGqoXDPwGQ44HKf78Yno8dy68G1NKrPNXzytAbPYZ0ELGaBCqG6LOmOzFf%2Fm9ws5KqORkxIfjtwMRj%2F158KEAfQF26TOsHQVd8pSX1ZN1zos7yqYM9Y3rddENwjuT3wWOyQYxfHPeo883c%2BhJUQCK49NONAWArs6C6F1VK7zEbjKVdkj3B90ZdH%2Fw%3D%3D&Expires=1770733231)
Paleta de cores do design system PlanFlow

A paleta segue a regra **60-30-10**:[^5][^6]
- **60% — Neutros** (Background, texto): Brancos, cinzas
- **30% — Primary** (Teal #20b2aa): Headers, botões principais, links
- **10% — Accent** (Gold #e8a838): Destaques, badges, CTAs especiais

#### Cores por Categoria (Tarefas & Calendário)
| Categoria | Cor | Hex |
|---|---|---|
| Trabalho | Azul | #5b6abf |
| Pessoal | Teal | #20b2aa |
| Saúde | Verde | #27ae60 |
| Urgente | Vermelho | #e74c3c |
| Estudo | Roxo | #8e44ad |
| Finanças | Dourado | #e8a838 |
| Social | Rosa | #e84393 |
| Outro | Cinza | #636e72 |

#### Dark Mode
| Elemento | Light | Dark |
|---|---|---|
| Background | #f8f9fa | #1a1a2e |
| Card/Surface | #ffffff | #16213e |
| Text Primary | #2d3436 | #f8f9fa |
| Text Muted | #636e72 | #a0a0b0 |
| Border | #dfe6e9 | #2a2a4a |
| Primary | #20b2aa | #20b2aa (mesmo) |

### 4.2 Tipografia
| Uso | Font | Peso | Tamanho |
|---|---|---|---|
| Título de página | Inter | Bold (700) | 28px |
| Subtítulo / Secção | Inter | Semi-Bold (600) | 20px |
| Corpo de texto | Inter | Regular (400) | 16px (mín.)[^5] |
| Labels / Captions | Inter | Medium (500) | 13px |
| Botões | Inter | Semi-Bold (600) | 15px |
| Monospace (código/timer) | JetBrains Mono | Medium | 32px (timer) |

**Porquê Inter?** É gratuita, desenhada especificamente para ecrãs, altamente legível em tamanhos pequenos, e tem excelente suporte de pesos.[^5]

### 4.3 Espaçamento & Grid
| Token | Valor | Uso |
|---|---|---|
| `space-xs` | 4px | Espaço entre ícone e label |
| `space-sm` | 8px | Padding interno de badges |
| `space-md` | 16px | Padding de cards, margens |
| `space-lg` | 24px | Separação entre secções |
| `space-xl` | 32px | Margens laterais mobile |
| `space-2xl` | 48px | Separação de módulos |

**Border Radius:**
- Botões: 8px
- Cards: 12px
- Modais: 16px
- Avatares: 50% (círculo)

**Sombras:**
- Card: `0 2px 8px rgba(0,0,0,0.08)`
- Modal: `0 8px 32px rgba(0,0,0,0.16)`
- Dropdown: `0 4px 16px rgba(0,0,0,0.12)`

### 4.4 Componentes Base
#### Botões
| Tipo | Estilo | Uso |
|---|---|---|
| Primary | Fundo teal, texto branco, bold | Ação principal (Guardar, Criar) |
| Secondary | Fundo transparente, borda teal | Ação secundária (Cancelar) |
| Ghost | Sem fundo, texto teal | Links, ações terciárias |
| Danger | Fundo vermelho | Eliminar, ações destrutivas |
| FAB (Floating) | Círculo teal, ícone "+" | Adicionar tarefa (mobile) |

#### Cards de Tarefa
```
┌─────────────────────────────────────────┐
│ ⬜ 🔴 Entregar relatório trimestral     │
│    📅 Hoje, 17:00  •  📁 Trabalho       │
│    ├── ✅ Recolher dados                 │
│    └── ⬜ Formatar documento             │
│                                ⋮ (menu)  │
└─────────────────────────────────────────┘
```
- Checkbox à esquerda
- Ponto de cor = prioridade
- Título em bold
- Metadata (data, categoria) em texto muted
- Subtarefas indentadas (se expandidas)
- Menu "..." à direita

#### Card de Hábito
```
┌───────────┐
│    🏃     │
│   Correr  │
│  🔥 12    │
│  ████░░░  │
└───────────┘
```
- Ícone/emoji no topo
- Nome do hábito
- Streak count com ícone de fogo
- Barra de progresso semanal

***

## 5. Mockups Concetuais
### 5.1 Vista Principal "Hoje" (Mobile)
![](https://user-gen-media-assets.s3.amazonaws.com/seedream_images/c3e8cec0-a0cc-4c9b-9f1d-ba6c87fe18f8.png?AWSAccessKeyId=ASIA2F3EMEYE5FACM3H2&Signature=joAnbHnn2UaKMVkbng4Jo1LCY74%3D&x-amz-security-token=IQoJb3JpZ2luX2VjEN7%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FwEaCXVzLWVhc3QtMSJHMEUCIQC%2FZ4s9jQyERgFYbMqrWaUJ8p2Z4Skn2bs%2B3Xm5AaRWyAIgMI%2BG81iys8PLJJQAxx8FXopyB3QolcRJqyBzf%2BLcXOUq%2FAQIpv%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FARABGgw2OTk3NTMzMDk3MDUiDBJrx8v48x0NjtHm6CrQBEkCRE%2B7qZkMHwFn%2FTofEz9XP7OuY3%2BBna2OQ2EifzllX%2BEVkyOToLWzqWLWbYm4srG09v8CQYrSoCyFDSsewY6CJu3aDuB8E47K8ylgaf454PSi6FTkE5vWn%2FvCBa2mcmW8fXc9UeypJL89TFGaUTi9pTw0A2QeU%2BpYSsDOKbPKhVKqqrrskBpQtbT14tTnrlRSNYxctyfjoHKjSExQxnLzwxDN0tD52jCT9r8M5YLxdVJ2%2F0KQjgnk98F4sB1CtMUp3HJNjihfQq0RjcC1B0IX8m9w%2FTzGVwAkjkREtVhfo0aFFPiXWredgVrfAcvf3iemFlt7vYq6wnrQUQok7Ak1ExlRizt1z5J4mblyAMCqGuIMlpWG7B6YkkalCAw%2BvSy4CifUdYAP2ZOOIgQcK97iHqIPRcRF4n%2BX%2FXyH4FZ5IJC42FGr0%2Bqb8exO762Igk%2Fd7LSse5RcjCx0a3d6iNAtuZnc4Q8cpOG2oBYZ963W1WLycTtzKpzMYTHZQB2bP%2FMm5p93xSjOkrr%2FkCgCsCNo8tM4NNAQC4sxzw3NKqhOyG3z318f6ieq%2FkyeB4i%2Bq6Q9n3dj47w8ADYCTsJUXsRcArqKDVpWPewMgi1qs1ph1eVzzNW4ErWmovjxLjldbrmW3Q9BEkYtLm2ggBWHIjzzb%2Fpx3gN1etb4gwivWavh2fSKz37xo6jyrIAVTySylf4liO4YJz8W%2B6aWiAbp9%2FnLNkTNwchyW5NbzihKKKqHrXHzG9WIOahp6DFVf1YGaRW9ABl4Kjr%2FLEARR8qVJGwws9uszAY6mAHBcYZrw2poGagswjNx%2FQGqoXDPwGQ44HKf78Yno8dy68G1NKrPNXzytAbPYZ0ELGaBCqG6LOmOzFf%2Fm9ws5KqORkxIfjtwMRj%2F158KEAfQF26TOsHQVd8pSX1ZN1zos7yqYM9Y3rddENwjuT3wWOyQYxfHPeo883c%2BhJUQCK49NONAWArs6C6F1VK7zEbjKVdkj3B90ZdH%2Fw%3D%3D&Expires=1770733231)
Mockup UI da vista principal "Hoje" da PlanFlow app

A vista "Hoje" é o ecrã que o utilizador vê ao abrir a app. Contém:
- **Header:** Saudação personalizada + data
- **Hábitos rápidos:** Linha horizontal scrollável com ícones circulares (tap para marcar)
- **Lista de tarefas:** Ordenada por prioridade, com checkboxes, cores de prioridade e hora
- **FAB:** Botão "+" flutuante no canto inferior direito para adicionar tarefa rapidamente
- **Bottom Nav:** 5 tabs sempre visíveis

### 5.2 Calendário & Dashboard (Light + Dark)
![](https://user-gen-media-assets.s3.amazonaws.com/seedream_images/56ba1159-ff69-4474-a828-63d961e05b24.png?AWSAccessKeyId=ASIA2F3EMEYE5FACM3H2&Signature=2QQ1UzOYPR6ArPeGcrYfOoHgqTE%3D&x-amz-security-token=IQoJb3JpZ2luX2VjEN7%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FwEaCXVzLWVhc3QtMSJHMEUCIQC%2FZ4s9jQyERgFYbMqrWaUJ8p2Z4Skn2bs%2B3Xm5AaRWyAIgMI%2BG81iys8PLJJQAxx8FXopyB3QolcRJqyBzf%2BLcXOUq%2FAQIpv%2F%2F%2F%2F%2F%2F%2F%2F%2F%2FARABGgw2OTk3NTMzMDk3MDUiDBJrx8v48x0NjtHm6CrQBEkCRE%2B7qZkMHwFn%2FTofEz9XP7OuY3%2BBna2OQ2EifzllX%2BEVkyOToLWzqWLWbYm4srG09v8CQYrSoCyFDSsewY6CJu3aDuB8E47K8ylgaf454PSi6FTkE5vWn%2FvCBa2mcmW8fXc9UeypJL89TFGaUTi9pTw0A2QeU%2BpYSsDOKbPKhVKqqrrskBpQtbT14tTnrlRSNYxctyfjoHKjSExQxnLzwxDN0tD52jCT9r8M5YLxdVJ2%2F0KQjgnk98F4sB1CtMUp3HJNjihfQq0RjcC1B0IX8m9w%2FTzGVwAkjkREtVhfo0aFFPiXWredgVrfAcvf3iemFlt7vYq6wnrQUQok7Ak1ExlRizt1z5J4mblyAMCqGuIMlpWG7B6YkkalCAw%2BvSy4CifUdYAP2ZOOIgQcK97iHqIPRcRF4n%2BX%2FXyH4FZ5IJC42FGr0%2Bqb8exO762Igk%2Fd7LSse5RcjCx0a3d6iNAtuZnc4Q8cpOG2oBYZ963W1WLycTtzKpzMYTHZQB2bP%2FMm5p93xSjOkrr%2FkCgCsCNo8tM4NNAQC4sxzw3NKqhOyG3z318f6ieq%2FkyeB4i%2Bq6Q9n3dj47w8ADYCTsJUXsRcArqKDVpWPewMgi1qs1ph1eVzzNW4ErWmovjxLjldbrmW3Q9BEkYtLm2ggBWHIjzzb%2Fpx3gN1etb4gwivWavh2fSKz37xo6jyrIAVTySylf4liO4YJz8W%2B6aWiAbp9%2FnLNkTNwchyW5NbzihKKKqHrXHzG9WIOahp6DFVf1YGaRW9ABl4Kjr%2FLEARR8qVJGwws9uszAY6mAHBcYZrw2poGagswjNx%2FQGqoXDPwGQ44HKf78Yno8dy68G1NKrPNXzytAbPYZ0ELGaBCqG6LOmOzFf%2Fm9ws5KqORkxIfjtwMRj%2F158KEAfQF26TOsHQVd8pSX1ZN1zos7yqYM9Y3rddENwjuT3wWOyQYxfHPeo883c%2BhJUQCK49NONAWArs6C6F1VK7zEbjKVdkj3B90ZdH%2Fw%3D%3D&Expires=1770733231)
Mockups do calendário semanal (light) e dashboard (dark mode)

O calendário semanal mostra **time blocks coloridos** por categoria. O dashboard (em dark mode) apresenta widgets de progresso com dados visuais ricos.

***

## 6. Especificações UX por Módulo
### 6.1 Tarefas — Fluxo de Criação
**Princípio:** A tarefa é criada em <5 segundos[^4]

```
Passo 1: Tap no FAB "+" (ou Ctrl+N no desktop)
         ↓
Passo 2: Campo de texto aparece (inline, sem modal)
         Escrever: "Reunião com cliente amanhã às 14h"
         ↓
Passo 3: Parser extrai automaticamente:
         Título: "Reunião com cliente"
         Data: Amanhã
         Hora: 14:00
         ↓
Passo 4: Enter para confirmar (ou tap fora)
         Tarefa aparece na lista + no calendário
```

**Edição rápida (swipe gestures em mobile):**
- Swipe direita → Marcar completa ✅
- Swipe esquerda → Adiar para amanhã 📅
- Long press → Menu completo (editar, mover, eliminar)

### 6.2 Calendário — Interação de Time Blocking
```
Passo 1: Vista semanal com horas (8h-22h)
         ↓
Passo 2: Arrastar tarefa da lista lateral → soltar na hora desejada
         OU tap num slot vazio → criar bloco
         ↓
Passo 3: Bloco aparece com cor da categoria
         Redimensionar arrastando a borda inferior
         ↓
Passo 4: Mover blocos entre dias com drag & drop
```

### 6.3 Hábitos — Fluxo de Check-in
```
Abrir tab Hábitos
    ↓
Grid de hábitos do dia (ícones circulares)
    ↓
Tap num hábito → Marca como feito (animação de confetti sutil)
    ↓
Streak atualiza: "🔥 13 dias seguidos!"
    ↓
Swipe para cima → Streak Calendar (quadrícula anual tipo GitHub)
```

### 6.4 Pomodoro — Fluxo de Sessão
```
Abrir tab Foco
    ↓
Selector: "No que vais trabalhar?" → Escolher tarefa da lista
    ↓
Timer grande (25:00) com botão Play
    ↓
Tap Play → Countdown começa
    ↓
Timer termina → Notificação + "Pausa de 5 min"
    ↓
Após 4 pomodoros → "Pausa longa de 15 min" sugerida
    ↓
Tempo registado automaticamente na tarefa
```

***

## 7. Responsive Design — 3 Breakpoints
### Mobile (< 768px)
- **Layout:** Single column
- **Navegação:** Bottom tab bar (5 ícones)
- **Calendário:** Vista dia (default), semana (scroll horizontal)
- **Dashboard:** Widgets empilhados (1 coluna)
- **FAB:** Visível no canto inferior direito
- **Sidebar:** Escondida, acessível via hamburger menu

### Tablet (768px - 1024px)
- **Layout:** Duas colunas (sidebar fixa + conteúdo)
- **Navegação:** Sidebar rail (ícones, expande no hover)
- **Calendário:** Vista semana (default)
- **Dashboard:** Widgets em grid 2x2
- **Tarefas:** Lista lateral + detalhe à direita (master-detail)

### Desktop (> 1024px)
- **Layout:** Três colunas possíveis (sidebar + lista + detalhe)
- **Navegação:** Sidebar expandida com labels
- **Calendário:** Vista semana completa com time blocks
- **Dashboard:** Widgets em grid 3x2 ou 4x2
- **Atalhos de teclado:** Ctrl+N (nova tarefa), Ctrl+K (command palette), Espaço (marcar completa)

### Layout Desktop (ASCII Wireframe)
```
┌──────────┬────────────────────────┬──────────────────┐
│ SIDEBAR  │     CONTEÚDO MAIN      │  PAINEL LATERAL  │
│          │                        │                  │
│ 📋 Tasks │  ┌──────────────────┐  │  📅 Mini Calendar│
│ 📅 Cal   │  │ Hoje, 10 Fev     │  │  ┌─────────────┐│
│ 🎯 Habits│  │                  │  │  │ Fev 2026    ││
│ ⏱️ Focus │  │ ⬜ Tarefa 1      │  │  │ ...         ││
│ 📊 Dash  │  │ ⬜ Tarefa 2      │  │  └─────────────┘│
│          │  │ ✅ Tarefa 3      │  │                  │
│ ───────  │  │ ⬜ Tarefa 4      │  │  ⏱️ Pomodoro     │
│ 📁 Work  │  │                  │  │  ┌─────────────┐│
│ 📁 Personal│ └──────────────────┘  │  │   24:35     ││
│ 📁 Health│                        │  │   ▶ Play    ││
│          │  [+ Adicionar Tarefa]   │  └─────────────┘│
│          │                        │                  │
│ ⚙️ Config │                        │  🎯 Hábitos Hoje │
│ ⭐ Pro   │                        │  ✅✅✅⬜⬜     │
└──────────┴────────────────────────┴──────────────────┘
```

***

## 8. Animações & Micro-interações
As animações são **subtis e funcionais**, nunca decorativas:[^4]

| Interação | Animação | Duração |
|---|---|---|
| Marcar tarefa completa | Checkbox → ✅ + riscar texto + fade | 300ms |
| Marcar hábito | Bounce + mini confetti (3-5 partículas) | 400ms |
| Abrir modal | Slide up + backdrop fade | 250ms |
| Trocar de tab | Crossfade + indicator slide | 200ms |
| Arrastar tarefa (drag) | Lift shadow + scale 1.02 | 150ms |
| Soltar tarefa (drop) | Settle bounce + flash de cor | 200ms |
| Pomodoro completo | Pulse ring + notificação | 500ms |
| Streak atinge recorde | Shake + emoji explosion | 600ms |

**Regra:** Todas as animações usam `ease-out` e nunca excedem 600ms.

***

## 9. Onboarding (3 Ecrãs)
### Ecrã 1: "Bem-vindo ao PlanFlow"
- Ilustração simples da app
- **"A tua vida. Um só lugar."**
- Botão: "Começar" →

### Ecrã 2: "Configura o teu dia"
- Pergunta: "A que horas começas o teu dia?" (slider 6h-10h)
- Pergunta: "Que áreas queres gerir?" (chips: Trabalho, Saúde, Estudo, Pessoal)
- Botão: "Seguinte" →

### Ecrã 3: "A tua primeira tarefa"
- Campo de texto pré-focado: "Escreve algo que tens de fazer hoje..."
- Utilizador escreve → tarefa aparece na lista com animação
- Botão: "Começar a Planear 🚀"

**Princípio:** O onboarding **cria dados reais** — quando termina, o utilizador já tem uma tarefa e uma configuração. Não é uma apresentação passiva.[^7][^4]

***

## 10. Acessibilidade (WCAG 2.1 AA)
| Requisito | Implementação |
|---|---|
| Contraste mínimo 4.5:1 | Todos os textos testados contra backgrounds[^6] |
| Tamanho mínimo touch target | 44x44px para todos os botões[^4] |
| Texto mínimo | 16px body, 13px captions (nunca menor) |
| Screen reader | Todos os botões com `aria-label` |
| Navegação por teclado | Tab order lógico, focus visible |
| Modo alto contraste | Toggle nas definições |
| Reduzir animações | Respeitar `prefers-reduced-motion` |

***

## 11. Ferramentas de Design Recomendadas
| Fase | Ferramenta | Custo |
|---|---|---|
| Wireframes rápidos | Papel + caneta / Excalidraw | Grátis |
| Wireframes digitais | Figma (free tier) | Grátis |
| UI Design final | Figma | Grátis (até 3 projetos)[^7] |
| Protótipo interativo | Figma prototyping | Grátis |
| Ícones | Lucide Icons (open source) | Grátis |
| Ilustrações | unDraw.co | Grátis |
| Paleta de cores | Coolors.co | Grátis |
| Inspiração | Dribbble, Mobbin.com | Grátis |

***

Este documento serve como **bíblia de design** para toda a equipa (mesmo que sejas só tu). Cada decisão de cor, espaçamento, animação ou layout deve passar por estes princípios. Imprime a paleta de cores e os wireframes, cola-os ao lado do ecrã, e consulta-os cada vez que estiveres a escrever código.

O próximo passo é abrir o **Figma**, criar o projeto "PlanFlow", e começar a desenhar os wireframes low-fidelity dos 5 ecrãs principais seguindo a arquitetura de informação e os layouts descritos acima.

---

## References

1. [18 Best Daily Planner Apps for Productivity (Tested & Reviewed)](https://plaky.com/blog/best-daily-planner-apps/) - Best daily planner apps in 2025 · 1. Plaky · 2. Google Calendar · 3. Notion · 4. Clockify · 5. Todoi...

2. [I tested TickTick and found it one the most user-friendly, feature-rich ...](https://www.techradar.com/reviews/ticktick) - TickTick is a reliable task management app with broad features, an intuitive interface, and valuable...

3. [Structured Daily Planner: Optimize Your Time Management](https://structured.app) - Structured combines all your tasks and to-dos into a single visual timeline. · Split your day. into ...

4. [15 Mobile App UX Design Tips & Latest Trends in 2025 | MTechZilla](https://www.mtechzilla.com/blogs/mobile-app-ux-design-tips-trends) - The Mobile App UX best practices include performance optimization, responsive and adaptive layouts, ...

5. [Color Palettes & Typography in Mobile App Design - SDB Agency](https://www.sdbagency.com/blog/typography-color-palettes-mobile-app) - Want to make a killer mobile app design? Learn how to choose the right colors and typography that st...

6. [UI Color Palette 2026: Best Practices, Tips, and Tricks for Designers](https://www.interaction-design.org/literature/article/ui-color-palette) - Stay ahead in design with our 2026 UI color palette insights! Discover best practices, tips, and tri...

7. [How to Build a 2025 App-Like Planner - The Pink Ink](https://the-pinkink.com/blog/how-to-build-2025-app-like-planner) - In this blog post, we're going to break down what goes into an app-like planner and how you can crea...

