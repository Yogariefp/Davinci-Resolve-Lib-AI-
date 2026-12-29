-- Tests "Zoth Library.lua" against a pretend Resolve. Run: fuscript resolve/test_link.lua   (from the project folder)
-- With ZOTH_SCRIPT and ZOTH_LOG set it acts as one menu click, for library/test_link.py.
-- The script only gets what Resolve's Scripts menu allows (checked in 21.2.2 Free): no io, require, package or os.execute.
local env = { ZOTH_TEST = true, os = { clock = os.clock, date = os.date, difftime = os.difftime, getenv = os.getenv, time = os.time, tmpname = os.tmpname } }
for _, n in ipairs({ "assert", "error", "ipairs", "math", "next", "pairs", "pcall", "print", "select", "string", "table", "tonumber", "tostring", "type", "unpack" }) do env[n] = _G[n] end
local file = assert(io.open(os.getenv("ZOTH_SCRIPT") or "resolve/Zoth Library.lua", "rb")); local source = file:read("*a"); file:close()
local M, REQUEST = setfenv(assert(loadstring(source, "=Zoth Library.lua")), env)()
local function store() local d = {}; return { GetData = function(_, k) return d[k] end, SetData = function(_, k, v) d[k] = v end } end
local bad = 0
local function check(what, ok, extra) if not ok then bad = bad + 1 end print((ok and "ok   " or "FAIL ") .. what .. (ok and "" or "  -> " .. tostring(extra))) end

local uid = 0
-- Inside Resolve every returned list also carries a number under a text key
local function L(t) local r = { __flags = 256 }; for i, v in ipairs(t) do r[i] = v end return r end
local function world(o)
  o = o or {}
  local w = { tracks = { video = {}, audio = {} }, locked = {}, log = {}, head = 86400 + (o.head or 0), page = o.page or "edit", clamp = o.clamp }
  local tl = {}
  function w.clip(kind, track, from, to, typ)
    uid = uid + 1; local it = { s = 86400 + from, e = 86400 + to, kind = kind, id = "u" .. uid, typ = typ or kind }
    function it:GetStart() return self.s end function it:GetEnd() return self.e end function it:GetDuration() return self.e - self.s end
    function it:GetUniqueId() return self.id end function it:GetType() return self.typ end function it:GetName() return self.id end
    function it:AddEffect(c, id) w.log[#w.log + 1] = "effect " .. self.id .. " " .. id; return {} end
    function it:AddTransition(t) if o.no_center and t.alignment == "center" then return nil end w.log[#w.log + 1] = "trans " .. self.id .. " " .. t.position .. " " .. t.alignment .. " " .. t.type; return {} end
    while #w.tracks[kind] < track do table.insert(w.tracks[kind], {}) end
    table.insert(w.tracks[kind][track], it); return it
  end
  w.tracks.video[1], w.tracks.audio[1] = {}, {}
  function tl:GetSetting() return o.fps or 24.0 end
  function tl:GetStartTimecode() return "01:00:00:00" end function tl:GetStartFrame() return 86400 end
  function tl:GetCurrentTimecode() return M.frame_to_tc(w.head, 24, false) end
  function tl:SetCurrentTimecode(tc) w.head = M.tc_to_frame(tc, 24); if w.clamp then w.head = math.min(w.head, 86400 + w.clamp) end return true end
  function tl:GetTrackCount(k) return #(w.tracks[k] or {}) end
  function tl:GetItemListInTrack(k, i) return L(w.tracks[k][i]) end
  function tl:GetIsTrackLocked(k, i) return w.locked[k .. i] or false end
  function tl:AddTrack(k) table.insert(w.tracks[k], {}); return true end
  function tl:GetSelectedClips() return L(o.selected and o.selected(w) or {}) end
  function tl:GetCurrentVideoItem() for i = #w.tracks.video, 1, -1 do for _, it in ipairs(w.tracks.video[i]) do if it.s <= w.head and it.e > w.head then return it end end end end
  function tl:SetClipsLinked(t) w.linked = #t; return true end
  local function insert(name)
    if name == "nope" then return nil end
    for _, t in ipairs(w.tracks.video) do for _, it in ipairs(t) do if it.e > w.head then w.rippled = true end end end
    return w.clip("video", 1, w.head - 86400, w.head - 86400 + 120, "generator")
  end
  function tl:InsertFusionTitleIntoTimeline(n) return insert(n) end function tl:InsertFusionGeneratorIntoTimeline(n) return insert(n) end
  function tl:DeleteClips(l) for _, x in ipairs(l) do for _, t in ipairs(w.tracks.video) do for i = #t, 1, -1 do if t[i] == x then table.remove(t, i) end end end end return true end
  function tl:MoveItems(l, p)
    if o.no_move then return false end
    local it = l[1]; self:DeleteClips(l); local d = it.e - it.s; it.s, it.e = p.startFrame, p.startFrame + d; table.insert(w.tracks.video[p.trackIndex], it); w.moved = p; return true
  end
  local function folder(name) local f = { subs = {}, clips = {} }
    function f:GetName() return name end function f:GetSubFolderList() return L(f.subs) end function f:GetClipList() return L(f.clips) end return f end
  local root = folder("Master"); local pool, current = {}, root; w.imports = 0
  function pool:GetRootFolder() return root end function pool:GetCurrentFolder() return current end
  function pool:SetCurrentFolder(f) current = f; return true end function pool:AddSubFolder(p, n) local f = folder(n); table.insert(p.subs, f); return f end
  function pool:ImportMedia(l) if l[1]:match("%.svg$") then return L({}) end w.imports = w.imports + 1
    local c = { path = l[1] }; function c:GetClipProperty(k) return ({ ["File Path"] = c.path, FPS = "24", Frames = "240", Duration = "00:00:10:00", ["Audio Ch"] = c.path:match("silent") and "0" or "2" })[k] end
    table.insert(current.clips, c); return L({ c }) end
  function pool:AppendToTimeline(l) local a = l[1]; w.head = 86400 + 9999                                   -- Resolve may move the playhead
    local d = a.mediaPoolItem.path:match("%.png$") and 120 or 240
    return L({ w.clip(a.mediaType == 2 and "audio" or "video", a.trackIndex, a.recordFrame - 86400, a.recordFrame - 86400 + d) }) end
  function w.home() return current == root end
  local project = {}; function project:GetCurrentTimeline() if not o.none then return tl end end function project:GetMediaPool() return pool end
  local pm = {}; function pm:GetCurrentProject() return project end
  local calls = 0
  function w:GetProjectManager() return pm end function w:GetCurrentPage() return w.page end function w:OpenPage(p) w.page = p end
  function w:GetProductName() calls = calls + 1; if o.quit_after and calls > o.quit_after then return nil end return "DaVinci Resolve" end
  function w:GetEffectsList() return L({ { category = "fusion", id = "x/ZM Pop In", name = "ZM Pop In" }, { category = "ofx", id = "o", name = "nope" } }) end
  return w
end
local function at(w, kind, track, from) for _, it in ipairs(w.tracks[kind][track] or {}) do if it.s == 86400 + from then return it end end end

if os.getenv("ZOTH_SCRIPT") then                                          -- act as one menu click and write Resolve's log
  local w = world({ head = 50 }); w.clip("video", 1, 0, 500)
  local f = io.open(os.getenv("ZOTH_LOG"), "ab"); f:write((M.run(w, store(), REQUEST) or "nothing") .. "\n"); f:close(); return
end

local good = true
for _, f in ipairs({ 0, 1799, 1800, 17981, 17982, 107892, 2589407 }) do if M.tc_to_frame(M.frame_to_tc(f, 29.97, true), 29.97) ~= f then good = false end end
for f = 0, 40000 do if M.tc_to_frame(M.frame_to_tc(f, 59.94, true), 59.94) ~= f then good = false; break end end
check("drop-frame round trip", good); check("drop-frame known value", M.frame_to_tc(1800, 29.97, true) == "00:01:00;02", M.frame_to_tc(1800, 29.97, true))

local w = world({ head = 50 }); w.clip("video", 1, 0, 500); w.clip("audio", 1, 0, 500)
local ok, m = M.put(w, "Video", "a", "D:\\a.mp4")
check("video goes above, sound on a free track", ok and at(w, "video", 2, 50) and at(w, "audio", 2, 50) and m == "Placed on V2 + A2", m)
check("picture and sound linked, playhead and bin restored", w.linked == 2 and w.head == 86450 and w.home())
ok, m = M.put(w, "Video", "a", "D:/A.mp4"); check("same file is not imported twice", ok and w.imports == 1 and at(w, "video", 3, 50), m)
w = world(); ok, m = M.put(w, "Video", "s", "silent.mp4"); check("silent video, empty timeline -> V1 only", ok and m == "Placed on V1", m)
w = world(); w.clip("audio", 1, 300, 400); ok, m = M.put(w, "Audio", "b", "b.wav"); check("audio uses a gap that is long enough", ok and m == "Placed on A1", m)
w = world(); w.clip("audio", 1, 200, 400); ok, m = M.put(w, "Audio", "b", "b.wav"); check("audio avoids a gap that is too short", ok and m == "Placed on A2", m)
w = world(); w.locked.audio1 = true; ok, m = M.put(w, "Audio", "b", "b.wav"); check("locked track is skipped", ok and m == "Placed on A2", m)
w = world(); w.clip("video", 1, 5000, 5100); ok, m = M.put(w, "Image", "p", "p.png"); check("still never risks later clips", ok and m == "Placed on V2", m)
w = world(); ok, m = M.put(w, "Image", "p", "p.svg"); check("unsupported file gives a message", not ok and m:match("can't import"), m)
w = world({ none = true }); ok, m = M.put(w, "Audio", "b", "b.wav"); check("no timeline gives a message", not ok and m:match("Open a timeline"), m)

w = world({ head = 50, page = "color" }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Titles", "ZM Typewriter")
check("title lands at playhead on V2, nothing pushed", ok and at(w, "video", 2, 50) and not w.rippled and w.head == 86450 and w.page == "edit", m)
w = world({ head = 50, no_move = true }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Generators", "g"); check("failed move is undone", not ok and #w.tracks.video[1] == 1 and w.head == 86450, m)
w = world({ head = 50, clamp = 499 }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Titles", "t"); check("stops if the end can't be reached", not ok and not w.rippled and #w.tracks.video[1] == 1, m)
w = world({ head = 50 }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Titles", "nope"); check("missing title gives a message", not ok and m:match("Install it") and w.head == 86450, m)

w = world({ head = 50 }); local a = w.clip("video", 1, 0, 500); ok, m = M.put(w, "Effects", "ZM Pop In"); check("effect on clip under playhead", ok and w.log[1] == "effect " .. a.id .. " x/ZM Pop In", m)
w = world({ head = 50, selected = function(x) return { x.tracks.video[1][1] } end }); a = w.clip("video", 1, 0, 500); w.clip("video", 2, 0, 500)
ok, m = M.put(w, "Effects", "ZM Pop In"); check("selected clip under playhead wins", ok and w.log[1]:match(a.id .. " "), m)
w = world({ head = 50, selected = function(x) return { x.tracks.video[1][2] } end }); a = w.clip("video", 1, 0, 500); w.clip("video", 1, 500, 900)
ok, m = M.put(w, "Effects", "ZM Pop In"); check("selection elsewhere is ignored", ok and w.log[1]:match(a.id .. " "), m)
w = world({ head = 50 }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Effects", "nope"); check("missing effect gives a message", not ok and m:match("Install it"), m)
w = world({ head = 480 }); a = w.clip("video", 1, 0, 500); ok, m = M.put(w, "Transitions", "ZM Push Left"); check("transition on nearest cut", ok and w.log[1] == "trans " .. a.id .. " end center ZM Push Left", m)
w = world({ head = 10, no_center = true }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Transitions", "z"); check("transition falls back to another alignment", ok and w.log[1]:match("start left"), m)
w = world({ head = 900 }); w.clip("video", 1, 0, 500); ok, m = M.put(w, "Effects", "ZM Pop In"); check("no clip under playhead gives a message", not ok and m:match("playhead on a video clip"), m)

w = world({ head = 50 }); w.clip("video", 1, 0, 500); local keep, r = store(), { id = "abc", kind = "Titles", name = "t", path = "" }
check("click reports for the app", M.run(w, keep, r) == "Zoth Library [abc] ok: Placed on V2")
check("a doubled run does not place it twice", M.run(w, keep, r) == nil and #w.tracks.video == 2)
r.id = "def"; check("the next request runs at once", (M.run(w, keep, r) or ""):match("ok: Placed on V3"))
keep:SetData("ZothLibrary.Last", { id = "def", time = os.time() - 5 }); check("clicking again later places it again", (M.run(w, keep, r) or ""):match("ok: Placed on V4"))
check("click without a request explains itself", M.run(w, keep, nil):match("pick an item") and REQUEST == nil)
print(bad .. " failed"); os.exit(bad == 0 and 0 or 1)
