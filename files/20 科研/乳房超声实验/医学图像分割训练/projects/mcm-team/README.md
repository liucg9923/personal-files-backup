# MCM/ICM team project

This is the single local project reserved for the four-person Mathematical
Contest in Modeling (MCM/ICM) team. It is deliberately separate from the
private breast-ultrasound segmentation work in the parent workspace, so the
two manuscripts can be imported into two different Overleaf projects without
mixing data, figures, or collaborators.

## File layout

```text
mcm-team/
├── main.tex                 # only integration file opened for compilation
├── sections/                # one file per writing responsibility
│   ├── 00_summary.tex
│   ├── 01_problem.tex
│   ├── 02_model.tex
│   ├── 03_solution.tex
│   ├── 04_validation.tex
│   └── 05_conclusion.tex
├── references.bib           # shared bibliography; add sources here
├── .latexmkrc               # local build output under build/
└── README.md
```

The section files are intentionally small and independent. Assign one section
to one teammate at a time and let one person integrate cross references and
the final summary. This keeps simultaneous edits from colliding in `main.tex`.

## Overleaf setup

The single Overleaf project already prepared for this folder is
**MCM-ICM 团队协作主项目**. Keep that project as the team's only shared
writing surface; do not create one project per teammate or per section. Keep
the private segmentation paper in its separate Overleaf project. In the team
project, invite the other three teammates from Overleaf's Share dialog and use
Overleaf comments for decisions that affect the whole paper.

The current project URL is:
`https://www.overleaf.com/project/6ad312ab9bc2ef659dd45bd6`

The Share dialog is configured with link sharing off and the role selector set
to Editor. Enter the three teammates' own Overleaf accounts there when ready;
their email addresses were intentionally not placed in local files.

Do not put passwords, verification codes, SSH keys, API tokens, raw contest
submissions, or private datasets in this folder. GitHub/Overleaf login and
OAuth verification remain account-level actions in the browser; they are not
part of the paper files.

## Local build

From the parent VS Code workspace:

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
cd projects/mcm-team
latexmk -pdf -interaction=nonstopmode main.tex
```

Or open `projects/mcm-team/main.tex` in VS Code and run
`LaTeX Workshop: Build LaTeX project`. The generated PDF and auxiliary files
stay under `projects/mcm-team/build/` and should not be uploaded as source.

## Collaboration rule

Before changing a section, write the responsible person's name in the
Overleaf comment or team task list. Keep model assumptions, units, and
parameter definitions in `02_model.tex`; keep numerical checks and plots in
`04_validation.tex`; do not silently change a teammate's assumptions while
editing prose.
