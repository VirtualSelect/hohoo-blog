import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { devNull, tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";
import { ignoredBuildExitCode } from "../../astra-hero/scripts/ignore-build.mjs";

test("Astra compares the last deployment across a ten-commit shallow boundary", (t) => {
  const root = mkdtempSync(path.join(tmpdir(), "astra-ignore-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const source = path.join(root, "source");
  mkdirSync(source);
  const git = (cwd, args, options = {}) =>
    execFileSync("git", args, {
      encoding: "utf8",
      stdio: "pipe",
      ...options,
      cwd,
      env: {
        PATH: process.env.PATH,
        SystemRoot: process.env.SystemRoot,
        GIT_CONFIG_GLOBAL: devNull,
        GIT_CONFIG_NOSYSTEM: "1",
        GIT_ALLOW_PROTOCOL: "file",
        GIT_NO_LAZY_FETCH: "1",
      },
    }).trim();
  const commit = (message) =>
    git(source, [
      "-c",
      "user.name=Fixture",
      "-c",
      "user.email=fixture@example.invalid",
      "commit",
      "-qm",
      message,
    ]);
  git(source, ["init", "-q"]);
  git(source, ["config", "uploadpack.allowFilter", "true"]);
  writeFileSync(path.join(source, "package-lock.json"), "{}");
  git(source, ["add", "."]);
  commit("baseline");

  for (const relevant of [false, true]) {
    const previous = git(source, ["rev-parse", "HEAD"]);
    // Put the only dependency change precisely where HEAD~9 would miss it.
    for (let i = 0; i < 10; i++) {
      if (relevant && i === 0)
        writeFileSync(path.join(source, "package-lock.json"), '{"version":2}');
      writeFileSync(path.join(source, "news.md"), String(i));
      git(source, ["add", "."]);
      commit("content " + i);
    }
    const current = git(source, ["rev-parse", "HEAD"]);
    const checkout = path.join(root, "clone-" + relevant);
    git(root, [
      "clone",
      "-q",
      "--depth=10",
      pathToFileURL(source).href,
      checkout,
    ]);
    assert.throws(() => git(checkout, ["cat-file", "-e", previous]));
    const env = {
      VERCEL: "1",
      VERCEL_GIT_PREVIOUS_SHA: previous,
      VERCEL_GIT_COMMIT_SHA: current,
    };
    const requests = [];
    const compare = () =>
      ignoredBuildExitCode(env, (_, args, options) => {
        if (args.includes("fetch")) requests.push(args.at(-1));
        return git(checkout, args, options);
      });
    assert.equal(compare(), Number(relevant));
    assert.equal(git(checkout, ["rev-parse", "HEAD"]), current);
    assert.equal(git(checkout, ["cat-file", "-t", previous]), "commit");
    assert.equal(compare(), Number(relevant));
    assert.deepEqual(requests, [previous]);
  }
});

test("Astra only falls back to a credential-free GitHub URL for the expected repository", () => {
  const env = {
    VERCEL: "1",
    VERCEL_GIT_PROVIDER: "github",
    VERCEL_GIT_REPO_OWNER: "VirtualSelect",
    VERCEL_GIT_REPO_SLUG: "hohoo-blog",
    VERCEL_GIT_PREVIOUS_SHA: "a".repeat(40),
    VERCEL_GIT_COMMIT_SHA: "b".repeat(40),
  };
  const requests = [];
  const run = (_, args, options) => {
    if (args[0] === "rev-parse") return "true\n";
    if (args[0] === "cat-file") throw Error("no such commit");
    if (args.includes("fetch")) {
      requests.push({ args, options });
      if (args.includes("origin")) throw Error("no remote");
      return "";
    }
    if (args[0] === "diff") return "data/news/items.json\0";
    throw Error("unexpected git command");
  };
  assert.equal(ignoredBuildExitCode(env, run), 0);
  assert.equal(requests.length, 2);
  const { args, options } = requests[1];
  assert.deepEqual(args.slice(-2), [
    "https://github.com/VirtualSelect/hohoo-blog.git",
    env.VERCEL_GIT_PREVIOUS_SHA,
  ]);
  assert.ok(args.includes("credential.helper="));
  assert.ok(args.includes("--filter=blob:none"));
  assert.equal(options.env.GIT_TERMINAL_PROMPT, "0");
  assert.equal(options.env.GIT_ALLOW_PROTOCOL, "https");
  assert.ok(options.timeout > 0);
  assert.deepEqual(options.stdio, ["ignore", "pipe", "pipe"]);

  requests.length = 0;
  assert.equal(
    ignoredBuildExitCode({ ...env, VERCEL_GIT_REPO_OWNER: "other" }, run),
    1,
  );
  assert.equal(requests.length, 1);
  assert.equal(
    ignoredBuildExitCode(env, (...args) => {
      if (args[1].includes("fetch")) throw Error("offline");
      return run(...args);
    }),
    1,
  );
  assert.equal(
    ignoredBuildExitCode(env, (...args) => {
      if (args[1][0] === "diff") throw Error("incomplete comparison");
      return run(...args);
    }),
    1,
  );
});
