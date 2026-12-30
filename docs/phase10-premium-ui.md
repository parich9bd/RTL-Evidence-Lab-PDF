# Phase 10 — premium evidence workspace

This feature branch changes the presentation of the local workspace, not its extraction, evidence identity, review gates, session schema or export contracts. The stable release is `v0.1.0` on main. The welcome screen's paper, magnifier and JSON composition is an **illustration**, not a depiction of automated extraction. The **Try synthetic demo** button opens a locally bundled copy of the Phase 09.3 synthetic PDF through the same PDF inspection and review path as an uploaded file.

The visual direction uses warm paper colours, graphite, burnt orange, muted green and restrained studio-like shadows. The logo, icons and vector illustration were drawn specifically for this project in `frontend/app/visuals.tsx`; they are not assets from the referenced Gizmo collection. The requested DjectStudio page was inaccessible to the research tool, so the visual direction follows the written brief rather than a claim of direct visual inspection. There are no remote fonts, image CDNs, paid assets, AI-generated assets or added dependencies. The locally bundled [Vazirmatn font](../frontend/public/fonts/Vazirmatn-Regular.ttf) is distributed under its [SIL Open Font Licence](../frontend/public/fonts/Vazirmatn-OFL.txt). The demo PDF is a copy of the repository's [synthetic fixture](../fixtures/phase093/demo.pdf).

CSS gives the welcome illustration a short entrance, with subtle state transitions for groups, header links and review status. The PDF canvas and glyph geometry do not move during these effects. Reduced-motion preferences disable animations and transitions. English and Persian controls, keyboard-operable glyph buttons, visible focus, document switching, review decisions and local downloads remain available.

## Screenshots and evidence

The following browser captures use only the synthetic fixture. The workspace images show a proposal; export images follow **simulated test clicks** and are not evidence of human verification.

- Welcome: [English](phase10-welcome-en.png) · [Persian](phase10-welcome-fa.png)
- Evidence workspace: [English](phase10-workspace-en.png) · [Persian](phase10-workspace-fa.png)
- Export feedback: [English](phase10-export-en.png) · [Persian](phase10-export-fa.png)
- Stable baseline for visual comparison: [Phase 09.3 English](phase093-demo-en.png) · [Persian](phase093-demo-fa.png)

The browser suite tests the synthetic workflow in both languages, including PDF-to-overlay alignment, glyph selection, physical header linking, acceptance/rejection, group removal, session save/resume, re-confirmation and approved export. It also checks reduced motion and 390, 768 and 1440 pixel layouts for horizontal overflow. The stable release's [limitations and dependency audit](phase093-release.md) still apply; the product is local-only and not a production classifier or a real-world accuracy claim.
