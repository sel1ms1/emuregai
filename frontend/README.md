# EMURegAI frontend (React)

React 19 + TypeScript + Vite, styled with Tailwind CSS and shadcn/ui (Radix base,
Nova preset). Routing uses React Router; the admin panel will use TanStack Table
and Recharts.

## Setup (once)

```powershell
cd C:\Projects\EMU-RAG-Windows\frontend
npm install
```

## Run

Start the backend first (see `../backend/README.md`), then:

```powershell
npm run dev
```

Open http://127.0.0.1:5173. In development Vite forwards `/api/*` to the FastAPI
backend on port 8000; in production nginx does the same.

## Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Development server with hot reload |
| `npm run build` | Type-check and build into `dist/` |
| `npm test` | Vitest + React Testing Library |
| `npm run lint` | ESLint |
| `npm run format` | Prettier (`format:check` only checks) |

## Language

The portal texts switch between Turkish (default) and English with the globe
button in the top bar; `http://localhost:5173/?lang=en` opens it in English. The
Regulation Assistant itself is English-only, like the RAG prototype.

## Third-party assets

`public/emu-logo.png` is the official Eastern Mediterranean University logo
(https://www.emu.edu.tr/media/assets/images/logo/emu-dau-logo.png), used with the
university's permission for this project.

## Adding shadcn/ui components

```powershell
npx shadcn@latest add dialog
```

Generated components go to `src/components/ui/`. They are excluded from the
Fast Refresh lint rule because they export variant helpers next to components.
