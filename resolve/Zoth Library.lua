--[[ Workspace > Scripts > Zoth Library
Places the item last chosen with "Put in Resolve" in the Zoth Library window at the playhead.
Scripts started from this menu can edit the timeline but can't touch files or start programs, so the app writes
its request into the installed copy of this script (the REQUEST line) and Resolve reads it on every click. ]]
local REQUEST = nil --@@REQUEST@@
local BIN = "Zoth Library"
local M = {}

------------------------------------------------------------------ timecode
local function nominal(fps) return math.floor(fps + 0.5) end

function M.tc_to_frame(tc, fps)
  local h, m, s, sep, f = tc:match("(%d+):(%d+):(%d+)([:;.])(%d+)")
  if not h then error("Can't read the playhead position.", 0) end
  local n = nominal(fps); local mins = h * 60 + m
  local total = (mins * 60 + s) * n + f
  if sep == ";" then local d = nominal(n / 15); total = total - d * (mins - math.floor(mins / 10)) end
  return total, sep == ";"
end

function M.frame_to_tc(fr, fps, drop)
  local n = nominal(fps)
  if drop then
    local d = nominal(n / 15); local per10 = n * 600 - d * 9; local per1 = n * 60 - d
    local tens, rest = math.floor(fr / per10), fr % per10
    fr = fr + d * 9 * tens + (rest >= n * 60 and d * (1 + math.floor((rest - n * 60) / per1)) or 0)
  end
  local s = math.floor(fr / n)
  return string.format("%02d:%02d:%02d%s%02d", math.floor(s / 3600), math.floor(s / 60) % 60, s % 60, drop and ";" or ":", fr % n)
end

------------------------------------------------------------------ timeline helpers
-- Only the numbered entries: Resolve adds an extra number under a text key to the lists it returns.
local function list(t)
  local out = {}
  if type(t) == "table" then for _, v in ipairs(t) do out[#out + 1] = v end end
  return out
end

local function context(resolve, pages)
  local project = resolve:GetProjectManager():GetCurrentProject()
  local tl = project and project:GetCurrentTimeline()
  if not tl then error("Open a timeline in Resolve first.", 0) end
  if not pages[resolve:GetCurrentPage() or ""] then resolve:OpenPage("edit") end
  local fps = tonumber(tostring(tl:GetSetting("timelineFrameRate")):match("[%d.]+")) or 24
  local tc = tl:GetCurrentTimecode()
  local zero = M.tc_to_frame(tl:GetStartTimecode(), fps)
  local start = tl:GetStartFrame()
  local c = { project = project, tl = tl, fps = fps, tc = tc }
  function c.now() return start + M.tc_to_frame(tl:GetCurrentTimecode(), fps) - zero end
  local _, drop = M.tc_to_frame(tc, fps)
  function c.go(frame) tl:SetCurrentTimecode(M.frame_to_tc(frame - start + zero, fps, drop)) end
  c.frame = c.now()
  return c
end

local function busy(tl, kind, track, from, to, skip)
  for _, it in pairs(list(tl:GetItemListInTrack(kind, track))) do
    if it:GetUniqueId() ~= skip and it:GetStart() < to and it:GetEnd() > from then return true end
  end
  return false
end

-- Never covers existing clips. Video goes above everything in the range so it is visible; audio takes the first gap.
function M.free_track(tl, kind, from, to, skip)
  local n, pick = tl:GetTrackCount(kind), nil
  if kind == "video" then
    for i = n, 1, -1 do
      if busy(tl, kind, i, from, to, skip) then break end
      if not tl:GetIsTrackLocked(kind, i) then pick = i end
    end
  else
    for i = 1, n do
      if not tl:GetIsTrackLocked(kind, i) and not busy(tl, kind, i, from, to, skip) then pick = i; break end
    end
  end
  if pick then return pick end
  local ok
  if kind == "audio" then ok = tl:AddTrack("audio", "stereo") else ok = tl:AddTrack("video") end
  if not ok or tl:GetTrackCount(kind) <= n then error("Couldn't add a new " .. kind .. " track.", 0) end
  return n + 1
end

------------------------------------------------------------------ media files
local function same(a, b) return (a or ""):gsub("/", "\\"):lower() == (b or ""):gsub("/", "\\"):lower() end

local function pool_item(project, path)
  local pool = project:GetMediaPool(); local root, bin = pool:GetRootFolder(), nil
  for _, f in pairs(list(root:GetSubFolderList())) do if f:GetName() == BIN then bin = f end end
  if bin then
    for _, c in pairs(list(bin:GetClipList())) do if same(c:GetClipProperty("File Path"), path) then return pool, c end end
  end
  local before = pool:GetCurrentFolder()
  bin = bin or pool:AddSubFolder(root, BIN)
  if bin then pool:SetCurrentFolder(bin) end
  local got = list(pool:ImportMedia({ path }))
  if before then pool:SetCurrentFolder(before) end
  if not got[1] then error("Resolve can't import this file.", 0) end
  return pool, got[1]
end

-- Length on the timeline in frames. Unknown lengths and stills count as endless, so nothing after them is overwritten.
local function length(clip, kind, fps)
  if kind == "Image" then return math.huge end
  local own = tonumber(clip:GetClipProperty("FPS")) or fps
  local frames = tonumber(clip:GetClipProperty("Frames")) or 0
  if kind == "Video" and frames > 1 and own > 0 then return math.ceil(frames / own * fps) + 1 end
  local tc = tostring(clip:GetClipProperty("Duration") or "")
  if tc:match("%d+:%d+:%d+[:;.]%d+") then
    local h, m, s = tc:match("(%d+):(%d+):(%d+)")
    return math.ceil((h * 3600 + m * 60 + s + 1) * fps) + 1                -- rounded up to whole seconds
  end
  return math.huge
end

local function put_media(resolve, kind, name, path)
  local c = context(resolve, { edit = true, cut = true, fairlight = true })
  local pool, clip = pool_item(c.project, path)
  local to, placed, where = c.frame + length(clip, kind, c.fps), {}, {}
  local function add(track_kind, media_type)
    local track = M.free_track(c.tl, track_kind, c.frame, to)
    local got = list(pool:AppendToTimeline({ { mediaPoolItem = clip, mediaType = media_type, trackIndex = track, recordFrame = c.frame } }))
    if type(got[1]) ~= "table" and type(got[1]) ~= "userdata" then return false end
    placed[#placed + 1] = got[1]; where[#where + 1] = (track_kind == "video" and "V" or "A") .. track
    return true
  end
  local ok, sound = true, (tonumber(tostring(clip:GetClipProperty("Audio Ch")):match("%d+")) or 0) > 0
  if kind ~= "Audio" then ok = add("video", 1) end
  local silent = false
  if ok and (kind == "Audio" or (kind == "Video" and sound)) then
    local done = add("audio", 2)
    if kind == "Audio" then ok = done else silent = not done end
  end
  if #placed == 2 then c.tl:SetClipsLinked(placed, true) end
  c.tl:SetCurrentTimecode(c.tc)
  if not ok then error("Resolve refused to place it on the timeline.", 0) end
  return "Placed on " .. table.concat(where, " + ") .. (silent and " (its sound could not be placed)" or "")
end

------------------------------------------------------------------ templates
local MISSING = "Resolve doesn't know this preset. Install it and restart Resolve."

-- Resolve's insert command pushes later clips along, so insert after the last clip and move it to the playhead.
local function put_title(resolve, kind, name)
  local c = context(resolve, { edit = true, cut = true }); local tl, last = c.tl, c.tl:GetStartFrame()
  for _, k in ipairs({ "video", "audio", "subtitle" }) do
    for i = 1, tl:GetTrackCount(k) do
      for _, it in pairs(list(tl:GetItemListInTrack(k, i))) do last = math.max(last, math.ceil(it:GetEnd())) end
    end
  end
  local spot = math.max(last, c.frame)
  if spot ~= c.frame then c.go(spot) end
  if c.now() < last then tl:SetCurrentTimecode(c.tc); error("Couldn't reach the end of the timeline to insert it safely. Nothing was changed.", 0) end
  local item
  if kind == "Titles" then item = tl:InsertFusionTitleIntoTimeline(name) else item = tl:InsertFusionGeneratorIntoTimeline(name) end
  if not item then tl:SetCurrentTimecode(c.tc); error(MISSING, 0) end
  local ok, track = pcall(M.free_track, tl, "video", c.frame, c.frame + item:GetDuration(), item:GetUniqueId())
  local moved = ok and tl:MoveItems({ item }, { trackIndex = track, startFrame = c.frame })
  if not moved then tl:DeleteClips({ item }, false) end
  tl:SetCurrentTimecode(c.tc)
  if not moved then error(ok and "Resolve wouldn't move it to the playhead, so it was taken off again." or track, 0) end
  return "Placed on V" .. track
end

local function clip_at(c)
  for _, it in pairs(list(c.tl:GetSelectedClips())) do                      -- a selected clip wins, if the playhead is on it
    local t = it:GetType()
    if (t == "video" or t == "generator") and it:GetStart() <= c.frame and it:GetEnd() > c.frame then return it end
  end
  return c.tl:GetCurrentVideoItem() or error("Put the playhead on a video clip first.", 0)
end

local function put_effect(resolve, _, name)
  local c = context(resolve, { edit = true, cut = true }); local clip, id = clip_at(c), nil
  for _, e in pairs(list(resolve:GetEffectsList("video"))) do
    if e.category == "fusion" and (e.name == name or e.id == name) then id = e.id end
  end
  if not id then error(MISSING, 0) end
  if not clip:AddEffect("fusion", id) then error("Resolve wouldn't add it to " .. clip:GetName() .. ".", 0) end
  return "Added to " .. clip:GetName()
end

local function put_transition(resolve, _, name)
  local c = context(resolve, { edit = true, cut = true }); local clip = clip_at(c)
  local at = (c.frame - clip:GetStart() <= clip:GetEnd() - c.frame) and "start" or "end"
  for _, side in ipairs({ "center", "left", "right" }) do
    if clip:AddTransition({ type = name, category = "fusion", position = at, alignment = side }) then
      return "Added at the " .. at .. " of " .. clip:GetName()
    end
  end
  error("Resolve wouldn't add it at the " .. at .. " of " .. clip:GetName() .. ". The clips may need spare footage at the cut, or the preset isn't installed.", 0)
end

local ACTIONS = { Video = put_media, Audio = put_media, Image = put_media, Titles = put_title, Generators = put_title,
                  Effects = put_effect, Transitions = put_transition }

function M.put(resolve, kind, name, path)
  if not ACTIONS[kind] then return false, "Unknown item type: " .. tostring(kind) end
  local ok, msg = pcall(ACTIONS[kind], resolve, kind, name, path)
  return ok, tostring(msg)
end

------------------------------------------------------------------ menu click
-- Returns the line for Resolve's log, where the app looks for the outcome; nil when there is nothing to report.
function M.run(resolve, store, r)
  if not r then return "Zoth Library: pick an item in the Zoth Library window and click Put in Resolve first." end
  local last, now = store:GetData("ZothLibrary.Last"), os.time()
  if type(last) == "table" and last.id == r.id and now - last.time < 2 then return nil end     -- one click must not place it twice
  store:SetData("ZothLibrary.Last", { id = r.id, time = now })
  local ok, msg = M.put(resolve, r.kind, r.name, r.path)
  return "Zoth Library [" .. r.id .. "] " .. (ok and "ok" or "error") .. ": " .. msg:gsub("[\r\n]+", " ")
end

if ZOTH_TEST then return M, REQUEST end
local line = M.run(resolve, fusion, REQUEST)
if line then error(line, 0) end                                             -- only errors reach Resolve's log; print doesn't
