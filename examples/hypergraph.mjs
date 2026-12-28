// The library for JavaScript (Node). It talks with the command "hypergraph", one line of JSON at a time.
// Any other language can do the same in about as many lines.

import { spawn } from "node:child_process";
import { createInterface } from "node:readline";

// Open a folder. Give back one function for each door, and close().
export function open(folder = ".", { command = process.env.HYPERGRAPH ?? "hypergraph", changed = () => {} } = {}) {
  const library = spawn(command, ["talk", folder], { stdio: ["pipe", "pipe", "inherit"] });
  const waiting = new Map();
  let number = 0;
  let ended = null;

  // Tell everybody who still waits that no answer will come.
  const end = (reason) => {
    ended ??= reason;
    for (const { reject } of waiting.values()) reject(ended);
    waiting.clear();
  };
  library.on("error", end);
  library.on("exit", () => end(new Error("the library has ended")));
  library.stdin.on("error", end);

  // Each line is an answer to one question, or news for those who watch.
  createInterface({ input: library.stdout }).on("line", (line) => {
    const said = JSON.parse(line);
    if (said.came) return changed(said.came, said.went);
    const { resolve, reject } = waiting.get(said.id);
    waiting.delete(said.id);
    said.problem ? reject(new Error(said.problem)) : resolve(said.answer);
  });

  // Ask one question and wait for its answer.
  const ask = (question) =>
    new Promise((resolve, reject) => {
      if (ended) return reject(ended);
      waiting.set(++number, { resolve, reject });
      library.stdin.write(JSON.stringify({ id: number, ...question }) + "\n");
    });

  return {
    join: (first, word, ...others) => ask({ do: "join", things: [first, ...others], word }),
    find: (about, word) => ask({ do: "find", about, word }),
    get: (relation) => ask({ do: "get", relation }),
    things: () => ask({ do: "things" }),
    groups: () => ask({ do: "groups" }),
    group: (name, things) => ask({ do: "group", name, things }),
    takeOut: (relation) => ask({ do: "take_out", relation }),
    forget: (thing) => ask({ do: "forget", thing }),
    change: (join, takeOut) => ask({ do: "change", join, take_out: takeOut }),
    watch: () => ask({ do: "watch" }),
    close: () => library.stdin.end(),
  };
}
