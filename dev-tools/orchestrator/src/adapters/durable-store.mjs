import { BACKGROUND_CONTEXT } from "@earendil-works/chord/context";
import { createModels } from "@earendil-works/pi-ai/models";
import { createRegistry, defineEntry, defineExtension, Harness } from "@earendil-works/pi-durable";
import { openNodeSqliteStorage } from "@earendil-works/pi-durable/storage/sqlite/node";

const context = BACKGROUND_CONTEXT;
const RunEntry = defineEntry("orchestrator.run");
const QuestionEntry = defineEntry("orchestrator.question");
const ProbeEntry = defineEntry("orchestrator.probe");
const PAGE_SIZE = 100;

function suffixOf(id, marker) {
  const match = new RegExp(`${marker}(\\d+)$`).exec(id);
  return match ? Number(match[1]) : 0;
}

function probeOrder(a, b) {
  if (a.runId !== b.runId) return a.runId < b.runId ? -1 : 1;
  return suffixOf(a.id, "-p") - suffixOf(b.id, "-p");
}

function nextPageCursor(page) {
  return page.nextCursor ?? page.next;
}

function recordOf(entry) {
  const record = entry?.data?.record;
  return record ? structuredClone(record) : null;
}

/**
 * @param {string} storagePath
 */
export async function createDurableStore(storagePath) {
  const registry = createRegistry();
  registry.install(defineExtension({ name: "orchestrator", tasks: [] }));
  const harness = await Harness.open(
    await openNodeSqliteStorage(storagePath),
    { models: createModels(), registry },
    context,
  );

  const conversationByRun = new Map();

  async function scanPages(scan) {
    const items = [];
    let cursor;
    do {
      const page = await harness.commit((tx) => scan(tx, cursor), context);
      items.push(...page.items);
      cursor = nextPageCursor(page);
    } while (cursor !== null && cursor !== undefined);
    return items;
  }

  function listConversations() {
    return scanPages((tx, cursor) => tx.scanConversations({ order: "ascending" }, PAGE_SIZE, cursor));
  }

  function listEntries(conversationId) {
    return scanPages((tx, cursor) =>
      tx.scanEntries({ conversationId, order: "descending" }, PAGE_SIZE, cursor),
    );
  }

  async function newestEntryRecord(conversationId, kind) {
    const entries = await listEntries(conversationId);
    const found = entries.find((entry) => entry.kind === kind);
    return found ? recordOf(found) : null;
  }

  async function rebuildConversationMap() {
    conversationByRun.clear();
    for (const conversation of await listConversations()) {
      const record = await newestEntryRecord(conversation.id, RunEntry.kind);
      if (record?.id) conversationByRun.set(record.id, conversation.id);
    }
  }

  async function conversationForRun(runId) {
    if (!conversationByRun.has(runId)) await rebuildConversationMap();
    const conversationId = conversationByRun.get(runId);
    if (conversationId === undefined) throw new Error(`unknown run: ${runId}`);
    return conversationId;
  }

  async function appendSnapshot(conversationId, token, record) {
    const conversation = await harness.conversation(conversationId, context);
    if (!conversation) throw new Error(`unknown conversation: ${conversationId}`);
    await conversation.commit(async (tx) => {
      await tx.appendEntry(token, conversationId, { data: { record: structuredClone(record) } });
    }, context);
  }

  async function createRun(record) {
    const conversation = await harness.createConversation({ ownership: { kind: "ownerless" } }, context);
    await conversation.commit(async (tx) => {
      await tx.appendEntry(RunEntry, conversation.id, { data: { record: structuredClone(record) } });
    }, context);
    conversationByRun.set(record.id, conversation.id);
    return record;
  }

  async function saveRun(record) {
    const conversationId = await conversationForRun(record.id);
    await appendSnapshot(conversationId, RunEntry, record);
  }

  async function appendQuestion(record) {
    const conversationId = await conversationForRun(record.runId);
    await appendSnapshot(conversationId, QuestionEntry, record);
  }

  async function appendProbe(record) {
    const conversationId = await conversationForRun(record.runId);
    await appendSnapshot(conversationId, ProbeEntry, record);
  }

  async function getRun(id) {
    if (!conversationByRun.has(id)) await rebuildConversationMap();
    const conversationId = conversationByRun.get(id);
    if (conversationId === undefined) return null;
    return newestEntryRecord(conversationId, RunEntry.kind);
  }

  async function listRuns() {
    const runs = [];
    for (const conversation of await listConversations()) {
      const record = await newestEntryRecord(conversation.id, RunEntry.kind);
      if (record) runs.push(record);
    }
    return runs.sort((a, b) => a.createdSeq - b.createdSeq);
  }

  async function listQuestions() {
    const byId = new Map();
    for (const conversation of await listConversations()) {
      const entries = await listEntries(conversation.id);
      for (const entry of entries) {
        if (entry.kind !== QuestionEntry.kind) continue;
        const record = recordOf(entry);
        if (record?.id && !byId.has(record.id)) byId.set(record.id, record);
      }
    }
    return [...byId.values()].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  }

  async function listProbes() {
    const byId = new Map();
    for (const conversation of await listConversations()) {
      const entries = await listEntries(conversation.id);
      for (const entry of entries) {
        if (entry.kind !== ProbeEntry.kind) continue;
        const record = recordOf(entry);
        if (record?.id && !byId.has(record.id)) byId.set(record.id, record);
      }
    }
    return [...byId.values()].sort(probeOrder);
  }

  async function close() {
    await harness.close(context);
  }

  return { createRun, saveRun, appendQuestion, appendProbe, getRun, listRuns, listQuestions, listProbes, close };
}
