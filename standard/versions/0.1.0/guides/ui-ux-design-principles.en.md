# 2026-12-10 · 06 · UI and UX Design Principles by Work Stage

[한국어](ui-ux-design-principles.md) · English

Review draft for ADACA · 2026-12-10

This guide draws on the research, UI terminology, examples, and experiments in `frontend_information` to describe principles for web and app design. Start with the task, information priorities, presentation, or interaction that is changing, then select the principles that apply. For example, a details panel on a mobile map can involve responsive layout, background interaction, preservation of selection context, and keyboard focus. [Map of Software Engineering Principles](software-engineering-principles-map.en.md#overview) · [Common Engineering Workflow](engineering-workflow.en.md)

## Map of design principles

```mermaid
flowchart LR
    D[Help users understand and complete their task]
    D --> T[Tasks and content]
    D --> L[Information hierarchy and layout]
    D --> V[Color, typography, and imagery]
    D --> I[Interaction and layers]
    D --> M[Motion and state communication]
    D --> A[Accessibility and interface resilience]
    D --> S[Design systems and verification evidence]

    L --> G[Related information reads as a group]
    G -.-> X[Put the product title, price, and action in the same row]
    I --> R[Preserve task context from opening to closing]
    R -.-> Y[Use a nonmodal sheet when a map must remain interactive]
    V --> C[Use color to express visual roles]
    C -.-> Z[Assign distinct colors to text, the primary action, and selection]
```

Solid lines connect principles to specific design criteria. Dotted lines show implementation examples. Choose a pattern such as a nonmodal sheet based on whether the user needs to keep interacting with the background.

## Principles catalog

### Tasks and content

| Principle | What to evaluate |
|---|---|
| Start with the user's task | Can you identify who arrives, in what situation, and what they need to complete? |
| Make the first action clear | Can users tell what the service does and find the primary action from the first view? |
| Use real content and domain language | Did the review use actual copy, names, numbers, and images? Do actions and states use the terms people use in their work? |
| Turn references into design rationale | Can you explain which information order or interaction rule you observed in a reference and where it informs this screen? |

### Information hierarchy and layout

| Principle | What to evaluate |
|---|---|
| Visual hierarchy | Do size, weight, contrast, and whitespace establish the intended order for the heading, description, and primary action? |
| Perceptual grouping by meaning | Do proximity, similarity, and common region reflect real relationships? Can people tell, for example, which price belongs to which product? |
| Make flow and relationships visible | Do cues such as connectedness, good continuation, and common fate convey the intended order and relationships? |
| Match layout and density to the task | Do comparisons use consistent alignment and sequential content use a clear reading order? |
| Reflow information as width changes | Can users still find essential information and controls at narrower widths? Can they return from a detail view to their place in the list? |

### Color, typography, and imagery

| Principle | What to evaluate |
|---|---|
| Assign color by function | Do background, text, primary action, selection, and error have distinct roles? Does the same meaning use the same role? |
| Compare palettes with real content | Did you compare how hue, lightness, chroma, and coverage read alongside surrounding colors and photos while holding the content steady? |
| Communicate state through additional cues | Do text, icons, or shapes convey selection, error, and category in addition to color? |
| Check contrast on the rendered background | Can users distinguish text and essential controls against the actual background in each state, including different crops of text over photos? |
| Typography for reading | Do size, weight, line height, and wrapping support the reading order for actual headings, Hangul, numbers, and long labels? |
| Purposeful images and decoration | Does a photo, icon, or effect explain the product, state, location, or next action? Do visual treatments compete with the central content for attention? |

### Interaction and layers

| Principle | What to evaluate |
|---|---|
| Show the current state and next action | Can users distinguish selection, progress, completion, and failure and understand what they can do next? |
| Choose layers based on background interaction | Can users operate the page and panel together when comparison or exploration must continue? Is the active area clear when a decision must be completed first? |
| Distinguish foreground and background | Do depth, contrast, and position agree with the actual interaction about what is in front and what can be operated? |
| Preserve position and selection context | Is the relationship between a panel and its trigger or target clear? Does opening, navigating details, or closing preserve the right selection and position or return to the intended point? |
| Support cancellation, correction, and recovery | Can users cancel, retry, or restore a previous state after a mistaken choice or failure? |

### Motion and state communication

| Principle | What to evaluate |
|---|---|
| Give motion a defined role | What should motion explain about opening, transitioning, or relationships, and can users distinguish the before and after states? |
| Keep transitions responsive to input | Do rapid repeated inputs or closing mid-transition remain operable and end in the correct state? |
| Preserve meaning with reduced motion | Are state, spatial relationships, and completion still clear when large movements or decorative effects are reduced? |

### Accessibility and interface resilience

| Principle | What to evaluate |
|---|---|
| Support relevant input methods | Can users complete the same core task with mouse, touch, or keyboard where relevant? |
| Visible focus and predictable return | Does focus follow a logical order and remain visible? After an overlay closes, does focus return to the relevant control? |
| Programmatically available semantics | Can assistive technologies identify names, roles, selection, expanded states, and errors? |
| Preserve essentials at narrow widths and zoom | Do key content and controls remain available without clipping or obstruction? |
| Withstand real content and failure conditions | Do long text, empty results, slow loads, failed images, and data errors preserve the primary action or a recovery path? |

### Design systems and verification evidence

| Principle | What to evaluate |
|---|---|
| Reuse design roles | Are existing color, type, and spacing tokens or component variants reused for equivalent roles? |
| Connect shared rules to screen decisions | Were project rules applied and task-specific variations recorded with their rationale? |
| Compare alternatives with the same content before implementation | When changing information architecture, did you compare options with different first information, primary actions, and detail entry and return paths using the same content? |
| Interpret findings at the level the evidence supports | Were observed visual differences and browser interaction results checked individually? Where the decision depends on user response, do you have observations of users doing the task? |

<a id="ui.flow"></a>
## Applying the principles at each stage

Select rows based on the stage and what the work changes. For a new layer, decide during DESIGN whether background interaction is necessary, then try that interaction with the panel open during CHECK. [Applying Engineering Principles by Stage](applying-engineering-principles.en.md)

| Stage | Work condition | Applicable principles | Check and evidence to keep |
|---|---|---|---|
| <a id="ui.plan"></a>PLAN | New screen or change to an existing flow | Start with the user's task · Make the first action clear | Record the intended user, starting and completion states, and primary action in one sentence and a representative scenario. |
| PLAN | Brand, content, or accessibility constraints | Use real content and domain language · Support relevant input methods | Record the images, copy, and rules to preserve, representative widths and input methods, and the prior screen or task path. |
| PLAN | Evaluating whether a design improves an outcome | Interpret findings at the level the evidence supports | Set criteria for direct screen checks and criteria that require user observations. Record the prior state for comparison. |
| <a id="ui.design"></a>DESIGN | New information architecture or first view | Visual hierarchy · Compare alternatives with the same content before implementation | Find references by task and interaction. Compare alternatives that differ in first information and action paths with the same content. Record why an option was chosen. |
| DESIGN | Adding a panel, menu, or detail view | Choose layers based on background interaction · Preserve position and selection context | Specify panel placement, background interaction, initial focus, and close and return behavior by state on desktop and mobile. |
| DESIGN | Designing color, typography, or motion | Assign color by function · Typography for reading · Give motion a defined role | Specify color and type roles, contrast on real imagery, before and after states, and the information to preserve with reduced motion. |
| <a id="ui.do"></a>DO | Implementing a design and existing project rules | Reuse design roles · Connect shared rules to screen decisions | Record the selected tokens, components, variants, and exceptions. Populate the screen with real copy and data. |
| DO | Implementing interaction, responsive layout, or animation | Reflow information as width changes · Keep transitions responsive to input · Programmatically available semantics | Check that keyboard and touch, long status messages, repeated input during transitions, and reduced motion are reflected in code and accessibility states. |
| DO | Implementing asynchronous work or error feedback | Show the current state and next action · Support cancellation, correction, and recovery | Connect progress, completion, failure, and retry to actual states. Follow the software engineering guide's idempotency and repeated execution checks where retries apply. |
| <a id="ui.check"></a>CHECK | Changing screens or visual treatments | Perceptual grouping by meaning · Check contrast on the rendered background | Capture wide and narrow views using real content and check reading order, grouping, contrast, and clipping. Attach the viewport and state. |
| CHECK | Changing interaction or motion | Visible focus and predictable return · Preserve meaning with reduced motion | Perform the task from opening to selection, closing, and return. Record expected and observed focus, background interaction, touch, and reduced motion behavior. |
| CHECK | Content or external data can vary | Withstand real content and failure conditions · Interpret findings at the level the evidence supports | Exercise empty results, long content, loading, and failure. Record browser results and user observations individually. |
| <a id="ui.analysis"></a>ANALYSIS | Implementation differs from the design or a task is blocked | Start with the user's task · Connect shared rules to screen decisions | Return to PLAN if the goal changed, DESIGN if the hierarchy or interaction rules need revision, DO if the result differs from the decision, or CHECK if evidence is insufficient. |
| ANALYSIS | Interpreting differences between design options | Compare alternatives with the same content before implementation · Interpret findings at the level the evidence supports | Relate differences in color or size and differences in information order or interaction to what was observed. Record the task, state, width, and comparison conditions. |
| ANALYSIS | The same issue recurs across screens | Reuse design roles · Connect shared rules to screen decisions | Record when the problem occurs and what changed before and after, then carry the lesson into design criteria or component rules. |

## Worked examples from the source material

**Gyeol Ceramic Studio** compared a title over the hero image with a layout that gives the introduction and photo separate areas, using the same lead photo and primary content. The refined mobile layout put the title, introduction, and `View work` action before the photo. Each item expanded in place. In a 390 × 844 browser check, the top of the button moved from 502 px to 268 px, and closing the detail returned focus to the selected control. This evidence supports a comparison of the first-view hierarchy and focus return. Evaluating comprehension or preference calls for user observation on the relevant task. Evidence files are `design-experiment/보고서.md` and `design-experiment/refined/studio/DESIGN.md`.

**Layer Notes** tested nonmodal behavior with a task that required users to change map pins while a sheet was open. The reusable check covers whether the background remains operable, whether selecting a different pin updates the sheet, and where the user returns after closing it. Evidence files are `UI-레이어-용어와-동작.md` and `design-experiment/보고서.md`.

## Source material

Paths are relative to the supplied `frontend_information` folder.

| Material | Evidence used |
|---|---|
| `UI-UX-디자인-워크플로-조사.md`, `UI-디자인-레퍼런스.md` | Task definition, reference search by design decision, and comparison and selection with the same content |
| `UI-UX-공개-데이터셋과-게슈탈트-평가.md`, `웹-디자인-실무-용어.md` | Perceptual grouping, information hierarchy, and typography with real text |
| `UI-색감과-배색-가이드.md`, `오르르디자인-콘텐츠-사례.md` | Color roles and usage, brand imagery, and composition comparison |
| `UI-레이어-용어와-동작.md`, `UPFLOW-UI-레이아웃-유형.md` | Modal and nonmodal decisions, responsive layers, opening, closing, and returning focus |
| `ui-design-motion-snippets.js`, `디자인-실전-사례-모음.md` | Interaction and state examples, reduced motion, and pattern selection for work screens |
| `디자인-AI-Slop-검토-자료.md`, `design-experiment/보고서.md` | Reviewing design against the task, plus screen observations and browser checks from the 24-run pilot |
