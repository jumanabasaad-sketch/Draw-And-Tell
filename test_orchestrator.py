from backend.orchestrator import suggest, make_story

s = suggest("أنا حزين لأن صديقي لم يلعب معي")
print("اقتراح:", s["from_text"])

scenes, problems = make_story({"emotion": "حزن", "cause": s["from_text"]["cause"]}, "سامي")
print("\n".join(scenes), "\nمشاكل:", problems)

print(make_story({"emotion": "", "cause": "x"}, "سامي"))
print(make_story({"emotion": "حزن", "cause": "رأيت وحشاً"}, "سامي"))