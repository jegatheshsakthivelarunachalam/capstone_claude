// Test harness: runs the reporter workflow's github-script body with mocks.
// Usage: node reporter_harness.js <workflow.yml> <report.json|none> <conclusion>
const fs = require("fs");
const os = require("os");
const path = require("path");

const [, , workflowFile, reportFile, conclusion] = process.argv;
const lines = fs.readFileSync(workflowFile, "utf8").split(/\r?\n/);
// Locate the github-script step explicitly; refuse to guess if it is ambiguous.
const scriptSteps = lines
  .map((line, index) => (line.includes("actions/github-script") ? index : -1))
  .filter(index => index >= 0);
if (scriptSteps.length !== 1) {
  throw new Error(`expected exactly one github-script step, found ${scriptSteps.length}`);
}
const start = lines.findIndex(
  (line, index) => index > scriptSteps[0] && line.trim() === "script: |"
);
if (start < 0) {
  throw new Error("script: | not found after the github-script step");
}
const indent = lines[start].search(/\S/) + 2;
const body = [];
for (let index = start + 1; index < lines.length; index++) {
  if (lines[index].trim() !== "" && lines[index].search(/\S/) < indent) break;
  body.push(lines[index].slice(indent));
}

process.chdir(fs.mkdtempSync(path.join(os.tmpdir(), "reporter-")));
if (reportFile !== "none") {
  fs.mkdirSync("report");
  fs.copyFileSync(reportFile, "report/api-doc-sync-report.json");
}

const output = {};
const github = {
  rest: {
    actions: {
      listWorkflowRunArtifacts: async () => ({
        data: { artifacts: [{ name: "api-doc-sync-report", expired: false, id: 7 }] }
      })
    },
    issues: {
      listComments: {},
      updateComment: async () => {},
      createComment: async args => { output.body = args.body; }
    }
  },
  paginate: async () => []
};
const core = {
  warning: message => { output.warning = message; },
  setFailed: message => { output.failed = message; }
};
const context = {
  repo: { owner: "o", repo: "r" },
  serverUrl: "https://github.com",
  payload: { workflow_run: { id: 1, conclusion, pull_requests: [{ number: 5 }] } }
};

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
new AsyncFunction("github", "context", "core", "require", body.join("\n"))(
  github, context, core, require
).then(
  () => console.log(JSON.stringify(output)),
  error => { console.log(JSON.stringify({ thrown: error.message })); process.exit(1); }
);
