export const PORT_NAMES = ["Runtime", "Store", "LabelReader", "WorkSource", "HumanChannel"];

/**
 * @typedef {object} Job
 * @property {"issue"|"task"} kind
 * @property {number|null} issue
 * @property {string|null} text
 * @property {string|null} skill
 * @property {string|null} [ledgerExecution]
 *
 * @typedef {object} WorkerSpec
 * @property {string} taskText
 * @property {string} model
 * @property {string} thinking
 * @property {string} sessionId
 * @property {string} sessionDir
 * @property {string} parentAddress
 * @property {string} runLabel
 * @property {string|null} [folder]
 *
 * @typedef {object} WorkerFacts
 * @property {boolean} live
 * @property {string|null} state
 * @property {number|null} turn
 *
 * @typedef {object} EnvelopeRead
 * @property {string} raw
 * @property {number} cursor
 *
 * @typedef {object} ProbeRecord
 * @property {string} id
 * @property {string} runId
 * @property {string} workerAddress
 * @property {string} fact
 * @property {boolean} changed
 * @property {boolean} possiblyStuck
 * @property {number} at
 *
 * @typedef {object} WorkerStart
 * @property {string} machine
 * @property {string} address
 * @property {string} folder
 *
 * @typedef {object} LabelRead
 * @property {string[]} labels
 * @property {boolean} closed
 *
 * @typedef {object} WorkerRecord
 * @property {string} runId
 * @property {string} machine
 * @property {string} address
 * @property {string} folder
 * @property {string} sessionDir
 * @property {string} sessionId
 *
 * @typedef {object} RunRecord
 * @property {string} id
 * @property {"issue"|"task"} kind
 * @property {number|null} issue
 * @property {string|null} text
 * @property {string|null} skill
 * @property {string|null} label
 * @property {string} status
 * @property {WorkerRecord|null} worker
 * @property {WorkerRecord[]} workerHistory
 * @property {number} createdSeq
 * @property {string|null} ledgerExecution
 * @property {number} cursor
 * @property {number|null} lastFactAt
 * @property {string|null} probeFact
 * @property {boolean} possiblyStuck
 *
 * @typedef {object} QuestionRecord
 * @property {string} id
 * @property {string} runId
 * @property {string} kind
 * @property {string} question
 * @property {string|null} defaultText
 * @property {string} source
 * @property {string|null} answer
 * @property {boolean} sent
 *
 * @typedef {object} Runtime
 * @property {(spec: WorkerSpec) => Promise<WorkerStart>} startWorker
 * @property {(address: string, text: string) => Promise<void>} send
 * @property {(address: string) => Promise<WorkerFacts>} workerFacts
 * @property {(address: string, cursor: number) => Promise<EnvelopeRead|null>} unreadEnvelope
 * @property {(address: string, cursor: number) => Promise<EnvelopeRead>} waitForEnvelope
 *
 * @typedef {object} Store
 * @property {(record: RunRecord) => Promise<void>} createRun
 * @property {(record: RunRecord) => Promise<void>} saveRun
 * @property {(record: QuestionRecord) => Promise<void>} appendQuestion
 * @property {(record: ProbeRecord) => Promise<void>} appendProbe
 * @property {() => Promise<QuestionRecord[]>} listQuestions
 * @property {() => Promise<ProbeRecord[]>} listProbes
 * @property {(id: string) => Promise<RunRecord|null>} getRun
 * @property {() => Promise<RunRecord[]>} listRuns
 * @property {() => Promise<void>} close
 *
 * @typedef {object} LabelReader
 * @property {(issue: number) => Promise<LabelRead>} labelsForIssue
 *
 * @typedef {object} WorkSource
 * @property {(line: string) => Job|null} parseJobLine
 *
 * @typedef {object} HumanChannel
 * @property {(question: string) => Promise<string>} ask
 */
