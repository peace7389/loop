# Stage 21b: the briefs say where a queue is

Every replacement, by brief (before -> after).

## after_fix-2.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## after_fix-3.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## after_fix.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## after_fix2.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## again.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## again_again.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## asdg.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`

## fixed.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## funny.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## go.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## gogo.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## harness_fixed.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## lets_see.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## lets_seee.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## one-combined-queue.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## shared_queue.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## shared_queue_supervised.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## simple_go.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## simple_test.json

- `On sender's side packets wait in one queue of {l1.queue.length} packets;`
  -> `In sender, in front of its device on l1, packets wait in one queue of {l1.queue.length} packets;`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## three-hosts-2.json

- `On r's side of lc a scheduler divides the link between`
  -> `In r, in front of its device on lc, a scheduler divides that device's rate between`

## three-hosts-link-2.json

- `On r's side of lc, packets wait in one queue`
  -> `In r, in front of its device on lc, packets wait in one queue`
- `most packets the queue on r's side of link lc holds`
  -> `most packets the queue in r for link lc holds`

## three-hosts-link.json

- `On r's side of lc, packets wait in one queue`
  -> `In r, in front of its device on lc, packets wait in one queue`
- `most packets the queue on r's side of link lc holds`
  -> `most packets the queue in r for link lc holds`

## three-hosts-moves.json

- `On r's side of lc a scheduler divides the link between`
  -> `In r, in front of its device on lc, a scheduler divides that device's rate between`

## three-hosts.json

- `On r's side of lc a scheduler divides the link between`
  -> `In r, in front of its device on lc, a scheduler divides that device's rate between`

## three_hosts_neutral.json

- `On r's side of lc a scheduler divides the link between`
  -> `In r, in front of its device on lc, a scheduler divides that device's rate between`

## three_hosts_neutralprompts.json

- `On r's side of lc a scheduler divides the link between`
  -> `In r, in front of its device on lc, a scheduler divides that device's rate between`

## trap-2.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## trap.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## two-hosts-one-queue.json

- `On sender's side a scheduler hands packets to the link from one queue`
  -> `In sender, in front of its device on l1, a scheduler hands packets to that device from one queue`
- `The scheduler has no second queue to divide the link with.`
  -> `The scheduler has no second queue to divide the device's rate with.`
- `"meaning": "queue length at l1"`
  -> `"meaning": "length of sender's queue for l1"`

## two-hosts-open-2.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## two-hosts-open.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## two-hosts-udp-demand-2.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## two-hosts-udp-demand.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`

## wow.json

- `packets wait in two queues in front of the link,`
  -> `packets wait in two queues in front of its device on the link,`
- `A scheduler takes packets from the two queues and hands them to the link:`
  -> `A scheduler takes packets from the two queues and hands them to the sender's device on the link:`
- `Behind the scheduler the link's device has its own transmit buffer`
  -> `Behind the scheduler the sender's device has its own transmit buffer`
