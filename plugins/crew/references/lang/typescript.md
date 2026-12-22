# TypeScript / JavaScript

**Checks crew-verify runs** (auto-detected from package.json, using the repo's package manager): Prettier or Biome `--check` on changed files (when configured), the `lint` script, a typecheck script or `tsc --noEmit`, and the `test` script with `CI=1` so watch modes exit. Full mode adds the `build`, `test:integration` and `test:e2e` scripts, and `npm audit` or `pnpm audit`.

## Review traps
- Types that lie: `as` casts, non-null `!`, `any` (explicit or from untyped JSON), and `@ts-ignore`. External data (HTTP bodies, env vars, `JSON.parse`, local storage) must be validated at runtime (zod, valibot or similar) before it is typed.
- Unhandled promises: missing `await`, floating promises in event handlers, `forEach(async ...)` which does not wait, and `Promise.all` where one rejection should not discard the rest (use `allSettled`).
- Errors: `catch (e)` where `e` is `unknown`. Narrow it before use. Do not throw strings. Preserve the cause with `new Error(msg, { cause })`.
- Equality and coercion: `==`, truthiness checks on `0` and `""`, `parseInt` without a radix, floating-point money.
- Mutation of shared objects and arrays, especially React state and props, module-level caches, and default parameters.
- Node: sync fs or crypto in request paths, unbounded concurrency (`Promise.all` over thousands of items), missing timeouts on `fetch` (use `AbortSignal.timeout`), stream backpressure ignored.
- Security: `dangerouslySetInnerHTML` or `innerHTML` with user data, template-literal SQL, `child_process.exec` with interpolation, prototype pollution through object merging of untrusted input, open redirects, JWTs decoded but not verified, secrets in client bundles (`NEXT_PUBLIC_` and `VITE_` variables are public).
- `tsconfig`: `strict` off, `skipLibCheck` hiding real errors, and `noUncheckedIndexedAccess` missing for index-heavy code.
- Exported types and API shapes are a contract. Removing or narrowing fields breaks consumers.

## Testing
- Vitest or Jest for units, Testing Library for UI (query by role and text, not test ids), Playwright for end-to-end.
- Property tests with `fast-check`, HTTP mocking at the network layer with `msw`, mutation testing with Stryker.
- Fake timers for time-dependent code. Avoid snapshot tests as the only assertion.
