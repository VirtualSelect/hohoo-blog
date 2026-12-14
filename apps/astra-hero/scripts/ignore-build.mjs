import { execFileSync } from "node:child_process";
import { devNull } from "node:os";
import { fileURLToPath } from "node:url";
import path from "node:path";

const sharedFiles = new Set([
  "package.json",
  "package-lock.json",
  "npm-shrinkwrap.json",
  "pnpm-lock.yaml",
  "yarn.lock",
  ".node-version",
  ".nvmrc",
  ".npmrc",
  "vercel.json",
]);
export function affectsAstra(files) {
  return files.some(
    (file) =>
      file.startsWith("apps/astra-hero/") ||
      file.startsWith("src/components/AstraParticleHero/") ||
      sharedFiles.has(file),
  );
}

// A skipped build does not advance VERCEL_GIT_PREVIOUS_SHA. After ten
// unrelated commits the last deployed tree can fall outside a shallow clone.
function ensureBaseline(env, run, previous) {
  if (
    env.VERCEL !== "1" ||
    run(["rev-parse", "--is-shallow-repository"]).trim() !== "true"
  )
    return;
  try {
    run(["cat-file", "-e", `${previous}^{commit}`]);
    return;
  } catch {
    // Only the commit and trees are needed for a name-only diff without renames.
  }
  const fetch = [
    "fetch",
    "--quiet",
    "--depth=1",
    "--filter=blob:none",
    "--no-tags",
    "--no-recurse-submodules",
    "--no-write-fetch-head",
    "--refmap=",
  ];
  try {
    run([...fetch, "origin", previous], { timeout: 5000 });
  } catch (error) {
    // The build checkout may have no usable origin. A public GitHub repo
    // can still supply the pinned commit without a token or credential helper.
    if (
      env.VERCEL_GIT_PROVIDER !== "github" ||
      env.VERCEL_GIT_REPO_OWNER?.toLowerCase() !== "virtualselect" ||
      env.VERCEL_GIT_REPO_SLUG?.toLowerCase() !== "hohoo-blog"
    )
      throw error;
    run(
      [
        "-c",
        "credential.helper=",
        "-c",
        "http.extraHeader=",
        "-c",
        "http.followRedirects=false",
        ...fetch,
        "https://github.com/VirtualSelect/hohoo-blog.git",
        previous,
      ],
      {
        timeout: 5000,
        env: {
          PATH: process.env.PATH,
          GIT_CONFIG_NOSYSTEM: "1",
          GIT_CONFIG_GLOBAL: devNull,
          GIT_TERMINAL_PROMPT: "0",
          GIT_ALLOW_PROTOCOL: "https",
        },
      },
    );
  }
}

export function ignoredBuildExitCode(env = process.env, git = execFileSync) {
  // First deploys and same-commit rebuilds continue safely.
  if (env.ASTRA_FORCE_BUILD === "1") return 1;
  const previous = env.VERCEL_GIT_PREVIOUS_SHA;
  const current = env.VERCEL_GIT_COMMIT_SHA;
  if (
    ![previous, current].every((sha) => /^[a-f0-9]{40}$/i.test(sha || "")) ||
    previous === current
  )
    return 1;
  const run = (args, options = {}) =>
    git("git", args, {
      cwd: fileURLToPath(new URL("../../../", import.meta.url)),
      encoding: "utf8",
      timeout: 10000,
      // Keep remote URLs and Git diagnostics out of the build log.
      stdio: ["ignore", "pipe", "pipe"],
      env: {
        PATH: process.env.PATH,
        SystemRoot: process.env.SystemRoot,
        GIT_TERMINAL_PROMPT: "0",
        GIT_NO_LAZY_FETCH: "1",
      },
      ...options,
    });
  try {
    ensureBaseline(env, run, previous);
    const files = run([
      "diff",
      "--name-only",
      "--no-renames",
      "-z",
      previous,
      current,
      "--",
    ])
      .split("\0")
      .filter(Boolean);
    return affectsAstra(files) ? 1 : 0;
  } catch {
    return 1;
  }
}
if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  const code = ignoredBuildExitCode();
  console.log(
    code === 0
      ? "Skipping Astra: changes do not affect the particle app or its shared sources."
      : "Building Astra: relevant changes, explicit rebuild, or history unavailable.",
  );
  process.exitCode = code;
}
