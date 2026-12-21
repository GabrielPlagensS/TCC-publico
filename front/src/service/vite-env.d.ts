/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" usa dados simulados, sem precisar da API Python (npm run dev:mock). */
  readonly VITE_USAR_MOCK?: string;
  /** Duração, em ms, da busca simulada (padrão 9000). */
  readonly VITE_MOCK_DURACAO_MS?: string;
}
