// A cook book: a recipe and all it needs are one relation, however many things that are.
//
//   node cookbook.mjs                      writes three recipes and lists them
//   node cookbook.mjs eggs flour milk      says what can be cooked with these

import { open } from "./hypergraph.mjs";

const library = open(".");

try {
  await library.change([
    ["Pancakes", "needs", "eggs", "flour", "milk"],
    ["Omelette", "needs", "eggs", "butter"],
    ["Bread", "needs", "flour", "water", "yeast"],
  ]);
  const have = new Set(process.argv.slice(2));
  for (const { names } of await library.find(undefined, "needs")) {
    const [recipe, ...needed] = names;
    const missing = needed.filter((one) => !have.has(one));
    if (have.size === 0) console.log(`${recipe}: ${needed.join(", ")}`);
    else console.log(missing.length ? `${recipe}: still needs ${missing.join(", ")}` : `${recipe}: you can cook it now`);
  }
} finally {
  library.close();
}
