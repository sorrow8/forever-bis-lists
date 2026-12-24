-- Forever BiS Lists: the ranked gear lists of the Wowhead guides, in a window and in item tooltips.
-- A list keeps the guide's order, so "BiS 1" is the guide's first pick for the slot, "BiS 2" the next.
local ADDON, ns = ...

ns.QUALITY = { [0] = "9d9d9d", "ffffff", "1eff00", "0070dd", "a335ee", "ff8000" }
-- What can be had at each point of the game. A row the data marks with a phase is raid loot;
-- the pre-raid list leaves it out. A row marked upto = 0 belongs to a guide's separate pre-raid
-- list and is left out from Phase 1 on.
ns.PHASES = { { id = 0, name = "Pre-raid" }, { id = 1, name = "Phase 1" } }

local POS = { "ffd100", "c8ccd6", "d28b4c" } -- gold, silver, bronze

function ns.PosColor(pos)
	return POS[pos] or "7f7f86"
end

-- In combat the game hands some values to addons as "secret": they can't be compared or used as keys.
local function Plain(v)
	return not (issecretvalue and issecretvalue(v))
end

-- where an item comes from: its own line when the guide gives one per item, else every line
-- that is not for the other faction
local function SourceFor(row, i, side)
	if #row.src == #row.items and #row.items > 1 then
		return row.src[i][1]
	end
	local parts = {}
	for _, line in ipairs(row.src) do
		if not line[2] or line[2] == side then
			parts[#parts + 1] = line[1]
		end
	end
	if #parts == 0 then
		for _, line in ipairs(row.src) do
			parts[#parts + 1] = line[1]
		end
	end
	return table.concat(parts, " / ")
end

-- Turns the guide rows into one list per slot for the player's class, side and the chosen phase,
-- and indexes every item. A row whose items all belong to the other faction takes no place.
function ns.Build()
	local side = UnitFactionGroup("player") == "Alliance" and "A" or "H"
	local _, class = UnitClass("player")
	local phase = ns.db.phase or 0
	local specs, index = {}, {}
	for _, spec in ipairs(ns.data.specs) do
		if spec.class == class then
			specs[#specs + 1] = spec
			spec.raidRows = 0
			for _, slot in ipairs(spec.slots) do
				-- A guide with a raid list and a pre-raid list for the slot names some items in both:
				-- one the raid list has placed is not repeated by the pre-raid list under it.
				local list, pos, raided = {}, 0, {}
				for _, row in ipairs(slot.rows) do
					if row.phase then
						spec.raidRows = spec.raidRows + 1
					end
					-- upto: the last phase that shows the row (a guide's own pre-raid list, ranked on its own)
					if (row.phase or 0) <= phase and phase <= (row.upto or phase) then
						local placed = false
						for i, item in ipairs(row.items) do
							if (not item[2] or item[2] == side) and not (raided[item[1]] and not row.phase) then
								if row.phase then
									raided[item[1]] = true
								end
								if not placed then
									pos = pos + 1
									placed = true
								end
								local entry = {
									id = item[1], pos = pos, rank = row.rank, note = item[3],
									src = SourceFor(row, i, side), spec = spec, slot = slot,
								}
								list[#list + 1] = entry
								local known = index[item[1]]
								if not known then
									known = {}
									index[item[1]] = known
								end
								known[#known + 1] = entry
							end
						end
					end
				end
				slot.list = list
			end
		end
	end
	ns.class = class
	ns.specs = specs
	ns.index = index
end

-- Keeps only the lists of the player's own class in memory; the other classes' data is dropped.
local function DropOtherClasses()
	local _, class = UnitClass("player")
	local own, used = {}, {}
	for _, spec in ipairs(ns.data.specs) do
		if spec.class == class then
			own[#own + 1] = spec
			for _, slot in ipairs(spec.slots) do
				for _, row in ipairs(slot.rows) do
					for _, item in ipairs(row.items) do
						used[item[1]] = true
					end
				end
			end
		end
	end
	local items = {}
	for id, item in pairs(ns.data.items) do
		if used[id] then
			items[id] = item
		end
	end
	ns.data.specs = own
	ns.data.items = items
	collectgarbage("collect")
end

function ns.SpecByKey(key)
	for _, spec in ipairs(ns.specs) do
		if spec.key == key then
			return spec
		end
	end
	return ns.specs[1]
end

function ns.PhaseName()
	for _, p in ipairs(ns.PHASES) do
		if p.id == (ns.db.phase or 0) then
			return p.name
		end
	end
	return ns.PHASES[1].name
end

function ns.SetPhase(id)
	ns.db.phase = id
	ns.Build()
	if ns.Refresh then
		ns.Refresh()
	end
end

-- Item tooltips -----------------------------------------------------------

local function AddLines(tooltip, data)
	if not ns.index or not data or not tooltip or not tooltip.AddLine then
		return
	end
	local id = data.id
	if not Plain(id) or type(id) ~= "number" then
		return
	end
	local entries = ns.index[id]
	if not entries then
		return
	end
	local all = ns.db and ns.db.tooltipAll
	for _, e in ipairs(entries) do
		local tail = e.rank
		if e.note and e.note ~= "" then
			tail = tail .. ", " .. e.note
		end
		-- always shown: the first three places and everything the guide itself calls BiS
		-- (several trinkets can share that label), so none of them gets sold by mistake
		if e.pos <= 3 or e.rank:lower():find("bis", 1, true) then
			tooltip:AddLine(("|cff%sBiS %d|r  |cffffffff%s %s|r  |cff9a9aa2%s|r"):format(ns.PosColor(e.pos), e.pos, e.spec.name, e.slot.label, tail))
		elseif all then
			tooltip:AddLine(("|cff7f7f86BiS %d  %s %s  %s|r"):format(e.pos, e.spec.name, e.slot.label, tail))
		end
	end
end

local function HookTooltips()
	if TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall and Enum and Enum.TooltipDataType then
		TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tooltip, data)
			local ok, err = pcall(AddLines, tooltip, data)
			if not ok and ns.db and ns.db.debug then
				print("|cffffd100BiS Lists|r tooltip:", err)
			end
		end)
	end
end

-- Start-up ----------------------------------------------------------------

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent", function()
	ForeverBisListsDB = ForeverBisListsDB or {}
	local db = ForeverBisListsDB
	ns.db = db
	if db.tooltipAll == nil then
		db.tooltipAll = false
	end
	if type(db.spec) ~= "table" then
		db.spec = {} -- class -> the tab last open
	end
	if type(db.slot) ~= "table" then
		db.slot = {} -- spec -> the slot last open
	end
	local known = false
	for _, p in ipairs(ns.PHASES) do
		known = known or p.id == db.phase
	end
	if not known then
		db.phase = 0
	end
	DropOtherClasses()
	ns.Build()
	HookTooltips()
end)

-- /fbis first: Forever Leveling BiS also takes /bis, and then /bis may open either addon.
SLASH_FOREVERBISLISTS1 = "/fbis"
SLASH_FOREVERBISLISTS2 = "/bis"
SLASH_FOREVERBISLISTS3 = "/bislists"
SlashCmdList["FOREVERBISLISTS"] = function(msg)
	if not ns.db then
		return
	end
	msg = (msg or ""):lower():match("^%s*(.-)%s*$")
	if msg == "all" or msg == "top" then
		ns.db.tooltipAll = (msg == "all")
		print("|cffffd100BiS Lists|r: tooltips show " .. (ns.db.tooltipAll and "every listed item." or "the first three places and BiS items."))
		if ns.Refresh then
			ns.Refresh()
		end
		return
	end
	local show = false
	if msg ~= "" then
		-- "/fbis prot" opens that tab
		for _, spec in ipairs(ns.specs) do
			if spec.name:lower():find(msg, 1, true) == 1 then
				ns.db.spec[ns.class] = spec.key
				show = true
				break
			end
		end
	end
	if ns.Toggle then
		ns.Toggle(show)
	end
end
