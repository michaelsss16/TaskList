# Tasks: foco consistente da descrição ao criar tarefas

**Input**: Design documents from `/specs/002-consistent-task-description-focus/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the baseline before changing creation behavior.

- [X] T001 Run the existing unit suite from the repository root with `uv run python -m unittest discover -s tests -v`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Make the current creation contract explicit so each story can be tested independently.

**CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 Add a reusable plugin-source loader to `tests/unit/test_tasklist_creation.py` for focused creation-contract tests

**Checkpoint**: The test source loader is available and the baseline suite is green.

---

## Phase 3: User Story 1 - Avançar do título para a descrição (Priority: P1) MVP

**Goal**: Both creation flows move focus from title to description on Tab while preserving the title.

**Independent Test**: Open creation from the main window and the quick-add shortcut, type a title,
press Tab, and verify the description receives focus with the title unchanged.

### Tests for User Story 1

- [X] T003 [P] [US1] Add focused source tests that use `tests/unit/test_tasklist_creation.py` to verify explicit title-to-description Tab handling in `tests/unit/test_tasklist_focus.py`

### Implementation for User Story 1

- [X] T004 [US1] Add a title key handler to `QuickAddTaskDialog` in `addon/globalPlugins/TaskList/__init__.py` that maps Tab to `notesTextCtrl.SetFocus()` without changing the title
- [X] T005 [US1] Replace the title-only `wx.TextEntryDialog` in `TaskListDialog.addTask` with `QuickAddTaskDialog` in `addon/globalPlugins/TaskList/__init__.py`
- [X] T006 [US1] Map `data-model.md` `Tarefa em criação.título` and `Tarefa em criação.descrição` to `Tarefa persistida.text` and `Tarefa persistida.notes` when the main-window dialog completes in `addon/globalPlugins/TaskList/__init__.py`

**Checkpoint**: User Story 1 is independently testable in both creation flows.

---

## Phase 4: User Story 2 - Colar links pela tecla de atalho na criação rápida (Priority: P1)

**Goal**: Quick-add has no paste button, keeps Ctrl+V for text, and applies existing link handling.

**Independent Test**: Open quick-add, verify the paste button is absent, paste text with Ctrl+V,
and paste a valid link with Ctrl+V to verify description organization and no link-as-title.

### Tests for User Story 2

- [X] T007 [P] [US2] Add focused source tests that use `tests/unit/test_tasklist_creation.py` to verify the absent paste button and Ctrl+V link handling in `tests/unit/test_tasklist_clipboard.py`

### Implementation for User Story 2

- [X] T008 [US2] Remove the paste-button construction and binding from `QuickAddTaskDialog` in `addon/globalPlugins/TaskList/__init__.py`
- [X] T009 [US2] Bind Ctrl+V on the quick-add title control and route it to the existing clipboard handler in `addon/globalPlugins/TaskList/__init__.py`
- [X] T010 [US2] Keep the existing link recognition, URL normalization, description URL line, asynchronous title fetch, and failure message behavior in `addon/globalPlugins/TaskList/__init__.py`

**Checkpoint**: User Story 2 is independently testable without changing behavior in other controls.

---

## Phase 5: User Story 3 - Preservar os demais comportamentos de criação (Priority: P2)

**Goal**: Creation, editing, cancellation, persistence, and unrelated controls remain unchanged.

**Independent Test**: Exercise main-window creation, quick-add creation, cancellation, editing,
prioritization, movement, completion, reopening, and Ctrl+V outside the title.

### Tests for User Story 3

- [X] T011 [P] [US3] Add focused regression tests that use `tests/unit/test_tasklist_creation.py` to verify preserved creation and editing behavior in `tests/unit/test_tasklist_creation_regression.py`

### Implementation for User Story 3

- [X] T012 [US3] Preserve the selected main-window list, insertion position, task formatting, save, focus restoration, and feedback in `TaskListDialog.addTask` in `addon/globalPlugins/TaskList/__init__.py`
- [X] T013 [US3] Preserve quick-add completion, cancellation, Enter behavior, and task creation in `QuickAddTaskDialog` and `_openQuickAddDialog` in `addon/globalPlugins/TaskList/__init__.py`

**Checkpoint**: User Stories 1, 2, and 3 are independently functional and regressions are covered.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Finalize documentation and validate the complete feature.

- [X] T014 [P] Update the user-facing creation instructions in `readme.md` for title-to-description Tab and Ctrl+V behavior
- [X] T015 [P] Update the localized user-facing creation instructions in `addon/doc/pt_BR/readme.md`
- [X] T016 Run `uv run python -m unittest discover -s tests -v`
- [X] T017 Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, and `uv run prek run --all-files`
- [ ] T018 Run the manual scenarios in `specs/002-consistent-task-description-focus/quickstart.md` — bloqueada: o ambiente não oferece acesso desktop ao NVDA

---

## Phase 7: Correções pós-validação

**Purpose**: Preserve the original title on failed link fetches, invert global shortcuts, and publish version 1.5.1.

- [X] T019 [P] Add regression tests for title restoration, shortcut inversion, and version 1.5.1 in `tests/unit/test_tasklist_clipboard.py`, `tests/unit/test_tasklist_identity.py`, and `tests/e2e/test_tasklist_package.py`
- [X] T020 Preserve the original title when link metadata fetch fails in `addon/globalPlugins/TaskList/__init__.py`
- [X] T021 Invert `NVDA+J` and `NVDA+Shift+J` in `addon/globalPlugins/TaskList/__init__.py`, `readme.md`, and `addon/doc/pt_BR/readme.md`
- [X] T022 Publish version 1.5.1 in `buildVars.py`, `addon/manifest.ini`, `changelog.md`, `readme.md`, `addon/doc/pt_BR/readme.md`, and `DocumentaçãoTecnica.md`
- [X] T023 Run the full unit suite and static validation after the post-validation fixes

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately.
- **Foundational (Phase 2)**: Depends on Setup completion - blocks all user stories.
- **User Stories (Phase 3+)**: All depend on Foundational completion.
- **Polish (Final Phase)**: Depends on all desired user stories being complete.

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational - no dependency on other stories.
- **User Story 2 (P1)**: Can start after Foundational - reuses the dialog established by US1 but
  remains independently testable.
- **User Story 3 (P2)**: Can start after Foundational - verifies behavior preserved by US1 and US2.

### Within Each User Story

- Tests must be written and fail before implementation.
- Core dialog behavior before integration.
- Story complete before moving to the next priority.

### Parallel Opportunities

- T003, T007, and T011 can run in parallel because they create different test files.
- T014 and T015 can run in parallel because they update different documentation files.
- Once Foundational completes, User Stories 1 and 2 can be implemented in parallel by different
  developers, but both touch `addon/globalPlugins/TaskList/__init__.py`; coordinate edits to avoid
  conflicts.

---

## Parallel Example: User Story 1

```text
T003 [US1] Add focused source tests for Tab handling in tests/unit/test_tasklist_focus.py
T004 [US1] Add title key handling in addon/globalPlugins/TaskList/__init__.py
T005 [US1] Replace the title-only dialog in addon/globalPlugins/TaskList/__init__.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup.
2. Complete Phase 2: Foundational.
3. Complete Phase 3: User Story 1.
4. Stop and validate User Story 1 independently.
5. Deploy/demo if ready.

### Incremental Delivery

1. Complete Setup and Foundational.
2. Add User Story 1 and validate the two Tab flows.
3. Add User Story 2 and validate button removal plus Ctrl+V.
4. Add User Story 3 and validate preserved behavior.
5. Finish documentation and validation.

---

## Notes

- [P] tasks = different files, no dependencies.
- [Story] label maps task to specific user story for traceability.
- Each user story is independently completable and testable.
- Verify tests fail before implementing.
- Avoid vague tasks and same-file conflicts.
