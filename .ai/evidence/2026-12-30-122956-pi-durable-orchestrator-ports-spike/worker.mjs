import { BACKGROUND_CONTEXT } from "@earendil-works/chord/context";
import { createModels } from "@earendil-works/pi-ai/models";
import { obj, str } from "@earendil-works/pi-schema";
import { createRegistry, defineEntry, defineExtension, defineSignal, defineTask, Harness } from "@earendil-works/pi-durable";
import { openNodeSqliteStorage } from "@earendil-works/pi-durable/storage/sqlite/node";

const context = BACKGROUND_CONTEXT;
const Answer = defineSignal({ name: "spike.answer", version: 1, schema: obj({ text: str() }) });
const QuestionEntry = defineEntry("spike.question");
const Worker = defineTask({
  name: "spike.worker",
  version: 1,
  initial: () => ({ phase: "ask" }),
  phases: {
    ask: (task, runtime, ctx) => runtime.commit(() => ({
      status: "sleeping",
      signals: [Answer.key(task.input.key)],
      until: runtime.now() + task.input.deadlineMs,
      checkpoint: { phase: "answered" },
    }), ctx),
    answered: async (task, runtime, ctx) => {
      const state = await runtime.readSignal(Answer, task.input.key, ctx);
      const answer = state?.kind === "value" ? state.value.text : null;
      const wake = task.state.wake?.reason ?? "unknown";
      await runtime.commit(() => ({ status: "terminal", outcome: { status: "completed", result: { wake, answer } } }), ctx);
    },
  },
  abort: (_task, runtime, ctx) => runtime.commit(() => ({ status: "terminal", outcome: { status: "aborted" } }), ctx),
});

async function createWorker(harness, spec) {
  const question = `Question for ${spec.worker}?`;
  const key = `answer-${spec.worker}`;
  const conversation = await harness.createConversation({ ownership: { kind: "ownerless" } }, context);
  const created = await conversation.commit(async (tx) => {
    const entry = await tx.appendEntry(QuestionEntry, conversation.id, { data: { text: question } });
    const taskId = await tx.createTask(Worker, { worker: spec.worker, question, key, deadlineMs: spec.deadlineMs }, { ownership: { kind: "conversation" }, conversationId: conversation.id });
    return { entryId: entry.id, taskId };
  }, context);
  const record = { worker: spec.worker, question, key, signal: spec.signal === true, taskId: created.taskId, conversationId: conversation.id, entryId: created.entryId };
  console.log(JSON.stringify({ ev: "STORED", ...record }));
  return record;
}

async function settleAll(harness, records) {
  for (const record of records) {
    const settled = await harness.waitForTask(record.taskId, context);
    const result = settled.state.outcome.result;
    console.log(JSON.stringify({ ev: "SETTLED", worker: record.worker, taskId: record.taskId, conversationId: record.conversationId, question: record.question, wake: result.wake, answer: result.answer }));
  }
}

const [storagePath, mode, jsonArg] = process.argv.slice(2);
const registry = createRegistry();
registry.install(defineExtension({ name: "spike", tasks: [Worker] }));
const harness = await Harness.open(await openNodeSqliteStorage(storagePath), { models: createModels(), registry }, context);

if (mode === "basic" || mode === "sleep") {
  const specs = mode === "basic"
    ? [{ worker: "w1", deadlineMs: 60000, signal: true }, { worker: "w2", deadlineMs: 1500, signal: false }]
    : JSON.parse(jsonArg).workers;
  const records = [];
  for (const spec of specs) records.push(await createWorker(harness, spec));
  harness.resume();
  if (mode === "basic") {
    await new Promise((resolve) => setTimeout(resolve, 400));
    const first = records.find((record) => record.signal);
    const delivered = await harness.signal(first.taskId, Answer, first.key, { text: `Answer for ${first.worker}` }, context);
    console.log(JSON.stringify({ ev: "SIGNAL", worker: first.worker, result: delivered }));
    await settleAll(harness, records);
  } else {
    console.log(JSON.stringify({ ev: "READY", workers: records.map((record) => record.worker) }));
    await settleAll(harness, records);
  }
} else if (mode === "resume") {
  const records = JSON.parse(jsonArg).workers;
  harness.resume();
  for (const record of records) {
    const task = await harness.getTask(record.taskId, context);
    console.log(JSON.stringify({ ev: "RESUMED", worker: record.worker, taskId: task.id, conversationId: task.conversationId, question: task.input.question, status: task.state.status }));
    if (record.signal) {
      const delivered = await harness.signal(record.taskId, Answer, record.key, { text: `Answer for ${record.worker}` }, context);
      console.log(JSON.stringify({ ev: "SIGNAL", worker: record.worker, result: delivered }));
    }
  }
  await settleAll(harness, records);
} else {
  throw new Error(`unknown mode ${mode}`);
}
await harness.close(context);
