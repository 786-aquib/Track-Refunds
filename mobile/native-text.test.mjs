import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import ts from "typescript";

// JSX fragments pass their children straight to the enclosing native element.
for (const file of readdirSync(".").filter(name => name.endsWith(".tsx"))) {
  test(file + " renders literal strings inside text components", () => {
    const tree = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true);
    const errors = [];
    function walk(node, host) {
      if (ts.isJsxElement(node)) host = node.openingElement.tagName.getText(tree);
      const literal = ts.isJsxExpression(node) && node.expression && ts.isStringLiteralLike(node.expression)
        ? node.expression.text
        : ts.isJsxText(node) ? node.text.trim() : "";
      if (literal && !ts.isJsxAttribute(node.parent) && ["View","Animated.View","ScrollView","Pressable","Modal","KeyboardAvoidingView","SafeAreaView"].includes(host)) {
        const { line } = tree.getLineAndCharacterOfPosition(node.getStart(tree));
        errors.push(file + ":" + (line + 1) + " " + host + " contains " + JSON.stringify(literal));
      }
      ts.forEachChild(node, child => walk(child, host));
    }
    walk(tree);
    assert.deepEqual(errors, []);
  });
}
