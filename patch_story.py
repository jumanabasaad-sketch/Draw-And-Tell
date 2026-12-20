"""يستبدل عرض القصة النصي ببطاقات مصوّرة (StoryCards.jsx). آمن: يتوقف إن لم يجد النص."""
import pathlib
p = pathlib.Path("frontend/src/App.jsx")
s = p.read_text(encoding="utf-8")
if "StoryCards" in s:
    print("App.jsx ← معدَّل سابقاً"); raise SystemExit
OLD = '''      <div className="card">
        <p className="muted">المشهد {scene + 1} من {story.scenes.length}</p>
        <div style={{ fontSize: 56, textAlign: "center" }}>{sceneIcons(story.scenes[scene])}</div>
        <div className="scene">{story.scenes[scene]}</div>
        <div className="row">
          <button className="btn ghost" disabled={scene === 0} onClick={() => setScene(scene - 1)}>السابق</button>
          <button className="btn" disabled={scene === story.scenes.length - 1} onClick={() => setScene(scene + 1)}>التالي</button>
        </div>
      </div>
'''
NEW = '      <StoryCards scenes={story.scenes} scene={scene} setScene={setScene} preview={d.preview} emotion={d.emotion} name={d.nickname} />\n'
assert s.count(OLD) == 1, "لم أجد كتلة عرض القصة المتوقعة في App.jsx"
s = s.replace(OLD, NEW)
imp = 'import Activity, { sceneIcons } from "./Activity";'
assert s.count(imp) == 1
s = s.replace(imp, imp + '\nimport StoryCards from "./StoryCards";')
p.write_text(s, encoding="utf-8")
print("App.jsx ← تم التعديل")
