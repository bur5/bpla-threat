# Changelog

## 1.0.0 — not released yet

### Fixed
- Escaping from the training camp no longer puts you inside bedrock when your home chunk is unloaded.
- Players who were offline during the camp strike keep their belongings and game mode.
- Logging out in the van on the way to the camp no longer breaks the session.
- Passengers of the van no longer lose health when it drives through trees.
- Items from a destroyed chest are dropped nearby if something else now stands in its place; a second hit no longer deletes them.
- Blocks are no longer restored on top of a player or over your waterlogged blocks.
- After a server crash the outer part of the Maidan is not placed again over player builds.
- Villagers held in the draft van are not lost after a server crash.
- Camp uniform no longer replaces your own armour when `keepInventory` is on.
- Molotov cocktails respect spawn protection and adventure mode.
- Camp gates close again after a server restart.
- Belongings stored in the training camp survive a server crash right after the player logs out.
- `/bpla restore` with nothing to restore no longer makes the next crater heal instantly.
- Villagers no longer crowd in a corner of the shelter when there is a crater in front of the exit; they wait in their seats until it is restored.
- Villagers who are already in a shelter when an alert starts stay there instead of running to another one.
- Players who come back after the camp strike always share the same fate; it used to depend on how fast their computer loaded the world.
- Raid drones no longer hang motionless at the edge of the simulated area and keep the alert running.
- Building the training camp during the first draft raid no longer slows the server down; if it is not ready when the van arrives, the van waits.
- Villagers and animals standing in a crater are no longer buried alive when it is restored; the ground lifts them (and players) up.
- Rebuilding the training camp after a strike no longer leaves a second set of paintings and item frames; missiles of the strike no longer hang in the sky and hit the new camp.
- Building the training camp no longer litters it with thousands of dropped flowers and seeds, which slowed the server down when a player arrived.
- The arrow to the nearest shelter is no longer hidden behind the chat: for the first 10 seconds of an alert it is shown in large text.
- An attack or a half-built training camp from a closed single-player world no longer continues in the next one.
- Missile names in the launch message follow each player's language.
- Large on-screen hints (how to break free when detained, and several others) no longer run off the edges of the screen.

### Changed
- English translation is complete (draft raids, training camp, concerts).
- Requires Fabric Loader 0.19.5 or newer and Fabric API 0.166.0 or newer.

### Features
- Air raid alerts, drones, ballistic missiles, air defence and jamming with vanilla blocks.
- Automatic restoration of blocks, containers and mobs after attacks.
- Village shelters and evacuation of villagers.
- Maidan structure, draft raids, training camp, concerts, music discs, achievements and statistics.
