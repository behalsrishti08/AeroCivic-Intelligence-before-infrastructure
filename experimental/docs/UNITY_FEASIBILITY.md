# Unity + Cesium feasibility experiment (time-boxed; separate from the main application; NOT started)

Box: 4 hours total, after the Dec 2 submission unless the team decides otherwise. Output: a go/no-go note. Nothing here changes the production app.

| Question | Test | Pass criterion |
|---|---|---|
| Mac compatibility | Install Unity Hub and a Unity 6 editor on this Mac; open an empty project with the Cesium for Unity package (Apache-2.0, 1.23.2 per its release page) | Editor opens; Cesium georeference and a bundled-imagery tileset load without ion |
| Licensing | Read the Unity Personal eligibility terms and the new internal-deployment fee details from Unity's own pages | Written note quoting the revenue threshold and fee conditions; unresolved items listed |
| WebGL export | Build a scene with the globe and our two glTF models to WebGL | Build completes; loads in Chrome; file size and load time recorded |
| Backend integration | Call the lab server (`/api/lab/investigate`) from the build | A request returns and its evidence list is displayed |
| Performance | Record frame time on this Mac and memory in Chrome | Frame time and memory recorded; no pass number is invented in advance |
Known risks from public notes: Web build needs Unity 6+, hosting headers, up to 4 GB memory; Linux CI builds had problems. Decision rule: go only if all five rows pass and the experience adds something the Cesium page cannot (first-person walk-through of a conceptual site). Otherwise record "no-go" with reasons.
