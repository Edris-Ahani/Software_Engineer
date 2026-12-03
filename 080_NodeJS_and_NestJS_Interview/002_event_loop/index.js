/**
 * 002 — Event Loop phases & scheduling priority
 * Run: npm run 002
 *
 * Execution priority in Node.js (highest -> lowest):
 *   Priority 1: Synchronous code (Call Stack)
 *   Priority 2: process.nextTick queue (drains right after the current operation, before microtasks)
 *   Priority 3: Microtask queue (Promise.then and queueMicrotask share a single FIFO queue)
 *   Priority 4+: Event Loop macrotask phases (Timers -> Pending -> Poll [I/O] -> Check [setImmediate] -> Close)
 *
 * Label convention:
 *   <overallRunOrder>_run_<occurrenceInType>_<taskType>
 *   Example: "1_run_1_sync" = 1st to execute overall, 1st synchronous task.
 */
const fs = require("fs");
const { title, section, step, note, ok } = require("../_shared/logger");

title("002 | Event Loop & Task Queues");

section("1) Ordering: sync → nextTick → microtasks (Promise / queueMicrotask) → timers / immediate");
const order = [];

// [Priority 1 | Run #1] Synchronous (1st sync) — executes immediately on the Call Stack
order.push("1_run_1_sync");

// [Priority 4 | Run #10 or #11] Macrotask: Timers phase (1st setTimeout)
// At top-level (outside I/O), setTimeout(fn, 0) (clamped to 1ms) and setImmediate(fn) race non-deterministically
setTimeout(() => order.push("10_or_11_run_1_setTimeout"), 0);

// [Priority 4 | Run #10 or #11] Macrotask: Check phase (1st setImmediate)
// Can execute 10th or 11th relative to setTimeout(fn, 0) at top-level
setImmediate(() => order.push("10_or_11_run_1_setImmediate"));

// [Priority 2 | Run #4] nextTick queue (1st nextTick) — drains after all sync code, before microtasks
process.nextTick(() => order.push("4_run_1_nextTick"));

// [Priority 3 | Run #6] Microtask queue (1st Promise) — shares one FIFO queue with queueMicrotask
Promise.resolve().then(() => order.push("6_run_1_promise"));

// [Priority 3 | Run #7] Microtask queue (1st queueMicrotask) — queued after 1st Promise in the same FIFO queue
queueMicrotask(() => order.push("7_run_1_queueMicrotask"));

// [Priority 2 | Run #5] nextTick queue (2nd nextTick) — FIFO order within the nextTick queue
process.nextTick(() => order.push("5_run_2_nextTick"));

// [Priority 3 | Run #8] Microtask queue (2nd Promise) — queued after 1st queueMicrotask in the same FIFO queue
Promise.resolve().then(() => order.push("8_run_2_promise"));

// [Priority 3 | Run #9] Microtask queue (2nd queueMicrotask) — last item in the microtask queue
queueMicrotask(() => order.push("9_run_2_queueMicrotask"));

// [Priority 1 | Run #2] Synchronous (2nd sync) — executes on the Call Stack before any async callbacks
order.push("2_run_2_sync");

// [Priority 1 | Run #3] Synchronous (3rd sync) — finishes Call Stack, then nextTick -> microtasks -> Event Loop run
order.push("3_run_3_sync");

// [Priority 5 | Delayed Timer] Prints Section 1 results after 30ms and starts Section 2
setTimeout(() => {
  step("Observed order", order.join(" → "));
  note("Deterministic (#1-#9): sync → nextTick → microtasks (Promise & queueMicrotask share one FIFO queue)");
  note("Non-deterministic (#10-#11 at top-level): setTimeout(0) (Timers) vs setImmediate (Check) can race");
  ok("nextTick drains before Promise/queueMicrotask, and both drain before Event Loop macrotask phases");
  demoInsideIO();
}, 30);

function demoInsideIO() {
  section("2) Inside an I/O callback: setImmediate ALWAYS beats setTimeout(0)");

  // Poll phase: fs.readFile callback executes once the I/O operation finishes
  fs.readFile(__filename, () => {
    const ioOrder = [];

    // [Priority 4 | Run #5] Macrotask: Timers phase (1st setTimeout) — waits for the next Event Loop iteration
    setTimeout(() => ioOrder.push("5_run_1_setTimeout"), 0);

    // [Priority 3 | Run #4] Macrotask: Check phase (1st setImmediate) — ALWAYS runs right after Poll phase
    setImmediate(() => ioOrder.push("4_run_1_setImmediate"));

    // [Priority 2 | Run #2] Microtask queue (1st queueMicrotask) — queued before Promise in the shared FIFO queue
    queueMicrotask(() => ioOrder.push("2_run_1_queueMicrotask"));

    // [Priority 2 | Run #3] Microtask queue (1st Promise) — queued after queueMicrotask in the shared FIFO queue
    Promise.resolve().then(() => ioOrder.push("3_run_1_promise"));

    // [Priority 1 | Run #1] nextTick queue (1st nextTick) — drains immediately after this I/O callback returns
    process.nextTick(() => ioOrder.push("1_run_1_nextTick"));

    // [Priority 5 | Delayed Timer] Prints Section 2 results after 20ms and starts Section 3
    setTimeout(() => {
      step("Inside I/O callback order", ioOrder.join(" → "));
      note("Deterministic inside I/O (Poll phase): nextTick → queueMicrotask → promise (FIFO) → setImmediate (Check) → setTimeout (next Timers)");
      ok("From Poll phase, Event Loop always enters Check (setImmediate) before wrapping around to Timers (setTimeout)");
      demoStarvation();
    }, 20);
  });
}

function demoStarvation() {
  section("3) nextTick starvation (limited recursion demo)");
  let count = 0;
  const maxIterations = 5;
  const stamp = [];

  function recurse() {
    count += 1;
    // [Priority 1 | Runs #1..#5] Recursive nextTick — drains completely before the Event Loop advances to any phase
    stamp.push(`${count}_run_${count}_nextTick`);
    if (count < maxIterations) process.nextTick(recurse);
  }

  // [Priority 2 | Run #6] Macrotask: Check phase (1st setImmediate) — blocked until all recursive nextTicks finish
  setImmediate(() => stamp.push("6_run_1_setImmediate"));

  // [Priority 1 | Triggers Runs #1..#5] Enqueues the first nextTick callback
  process.nextTick(recurse);

  // [Priority 3 | Delayed Timer] Prints Section 3 results after 20ms and starts Section 4
  setTimeout(() => {
    step("Sequence", stamp.join(" → "));
    note("All recursive nextTicks (#1-#5) drain before setImmediate (#6) runs");
    ok("Unbounded process.nextTick recursion starves I/O, timers, and setImmediate");
    warnLag();
  }, 20);
}

function warnLag() {
  section("4) Event Loop lag (blocked main thread)");
  const expectedDelayMs = 50;
  const blockDurationMs = 80;
  const scheduledAt = Date.now();

  // [Priority 2 | Run #2] Macrotask: Timers phase (1st setTimeout)
  // Registered BEFORE the blocking loop so the 50ms timer expires while the Call Stack is still blocked
  setTimeout(() => {
    const actualDelayMs = Date.now() - scheduledAt;
    const lagMs = Math.max(0, actualDelayMs - expectedDelayMs);
    step("Timer requested", `${expectedDelayMs}ms`);
    step("Main thread blocked for", `${blockDurationMs}ms (sync)`);
    step("Timer actually fired after", `${actualDelayMs}ms`);
    step("Approx lag", `${lagMs}ms`);
    ok("Lag = blocked Event Loop → higher latency for everyone");
  }, expectedDelayMs);

  // [Priority 1 | Run #1] Synchronous blocking loop (1st sync) — blocks Call Stack for ~80ms, delaying the 50ms timer
  const blockUntil = Date.now() + blockDurationMs;
  while (Date.now() < blockUntil) {}
}
