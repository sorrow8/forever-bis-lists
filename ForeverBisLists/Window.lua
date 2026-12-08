-- The window: spec tabs and the phase on top, the slots with what you wear on the left, the ranked
-- list of the chosen slot on the right.
local ADDON, ns = ...

local W, LEFT_W, PAD = 780, 196, 12
local HEAD_H, SUB_H, FOOT_H = 44, 30, 28
local ROW_H, SLOT_H, MAX_ROWS = 34, 30, 14
local LIST_W = W - LEFT_W - PAD * 3
local H = HEAD_H + SUB_H + ROW_H * MAX_ROWS + FOOT_H + PAD

local GOLD = { 1, 0.82, 0 }
local frame
local slotButtons, rows, tabs = {}, {}, {}
local offset = 0

-- Small builders ------------------------------------------------------------

local function Fill(parent, layer, r, g, b, a)
	local t = parent:CreateTexture(nil, layer or "BACKGROUND")
	t:SetColorTexture(r, g, b, a or 1)
	return t
end

-- a line that stays one screen pixel thick at any UI scale
local function Thin(t, vertical)
	if PixelUtil and PixelUtil.SetHeight then
		if vertical then
			PixelUtil.SetWidth(t, 1, 1)
		else
			PixelUtil.SetHeight(t, 1, 1)
		end
	elseif vertical then
		t:SetWidth(1)
	else
		t:SetHeight(1)
	end
end

local function Outline(f, r, g, b, a)
	local top = Fill(f, "BORDER", r, g, b, a)
	top:SetPoint("TOPLEFT")
	top:SetPoint("TOPRIGHT")
	Thin(top)
	local bottom = Fill(f, "BORDER", r, g, b, a)
	bottom:SetPoint("BOTTOMLEFT")
	bottom:SetPoint("BOTTOMRIGHT")
	Thin(bottom)
	local left = Fill(f, "BORDER", r, g, b, a)
	left:SetPoint("TOPLEFT")
	left:SetPoint("BOTTOMLEFT")
	Thin(left, true)
	local right = Fill(f, "BORDER", r, g, b, a)
	right:SetPoint("TOPRIGHT")
	right:SetPoint("BOTTOMRIGHT")
	Thin(right, true)
end

local function Text(parent, font, justify)
	local fs = parent:CreateFontString(nil, "OVERLAY", font or "GameFontHighlight")
	fs:SetJustifyH(justify or "LEFT")
	fs:SetWordWrap(false)
	return fs
end

local function Hex(hex)
	return tonumber(hex:sub(1, 2), 16) / 255, tonumber(hex:sub(3, 4), 16) / 255, tonumber(hex:sub(5, 6), 16) / 255
end

-- the guide's own label, coloured the way the guides colour it
local function RankColor(rank)
	local low = rank:lower()
	if low:find("bis", 1, true) then
		return "ff8000"
	elseif low:find("great", 1, true) then
		return "a335ee"
	elseif low:find("good", 1, true) then
		return "3d8eea"
	end
	return "8a8a92"
end

-- Player state --------------------------------------------------------------

local function PlaceIn(slot, id)
	for _, e in ipairs(slot.list) do
		if e.id == id then
			return e.pos
		end
	end
end

-- "BiS 2" for one slot, "BiS 1 / -" for the two ring or trinket slots
local function SlotStatus(slot)
	local parts, any = {}, false
	for _, inv in ipairs(slot.inv) do
		local id = GetInventoryItemID("player", inv)
		local pos = id and PlaceIn(slot, id)
		if pos then
			any = true
			parts[#parts + 1] = ("|cff%s%d|r"):format(ns.PosColor(pos), pos)
		else
			parts[#parts + 1] = "|cff5a5a62-|r"
		end
	end
	if not any then
		return "|cff5a5a62-|r"
	end
	return "|cff9a9aa2BiS|r " .. table.concat(parts, " |cff5a5a62/|r ")
end

local function IsWorn(slot, id)
	for _, inv in ipairs(slot.inv) do
		if GetInventoryItemID("player", inv) == id then
			return true
		end
	end
	return false
end

local function IsOwned(id)
	if not (C_Item and C_Item.GetItemCount) then
		return false
	end
	local ok, n = pcall(C_Item.GetItemCount, id, true)
	return ok and type(n) == "number" and n > 0
end

-- Rows ----------------------------------------------------------------------

local function RowEnter(self)
	if not self.id then
		return
	end
	GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
	if GameTooltip.SetItemByID then
		GameTooltip:SetItemByID(self.id)
	else
		GameTooltip:SetHyperlink("item:" .. self.id)
	end
	GameTooltip:Show()
end

local function TipLeave()
	GameTooltip:Hide()
end

local function RowClick(self)
	if not self.id or not (IsShiftKeyDown() or IsControlKeyDown()) then
		return
	end
	local link
	if C_Item and C_Item.GetItemInfo then
		local ok, _, l = pcall(C_Item.GetItemInfo, self.id)
		link = ok and l or nil
	end
	if link and HandleModifiedItemClick then
		HandleModifiedItemClick(link)
	end
end

local function CreateRow(parent, i)
	local row = CreateFrame("Button", nil, parent)
	row:SetSize(LIST_W - 8, ROW_H)
	row:SetPoint("TOPLEFT", 0, -(i - 1) * ROW_H)

	row.bg = Fill(row, "BACKGROUND", 1, 1, 1, 0.025)
	row.bg:SetPoint("TOPLEFT", 0, -1)
	row.bg:SetPoint("BOTTOMRIGHT", 0, 1)
	local hl = row:CreateTexture(nil, "HIGHLIGHT")
	hl:SetColorTexture(1, 1, 1, 0.06)
	hl:SetAllPoints(row.bg)

	row.mark = Fill(row, "ARTWORK", 0.33, 0.82, 0.42, 1) -- worn: a green bar on the left edge
	row.mark:SetPoint("TOPLEFT", 0, -1)
	row.mark:SetPoint("BOTTOMLEFT", 0, 1)
	row.mark:SetWidth(2)

	row.badge = Fill(row, "ARTWORK", 0, 0, 0, 0.45)
	row.badge:SetSize(26, 26)
	row.badge:SetPoint("LEFT", 8, 0)
	row.num = Text(row, "GameFontNormalLarge", "CENTER")
	row.num:SetPoint("CENTER", row.badge, "CENTER", 0, 0)

	row.iconEdge = Fill(row, "ARTWORK", 0, 0, 0, 1)
	row.iconEdge:SetSize(28, 28)
	row.iconEdge:SetPoint("LEFT", row.badge, "RIGHT", 8, 0)
	row.icon = row:CreateTexture(nil, "OVERLAY")
	row.icon:SetSize(26, 26)
	row.icon:SetPoint("CENTER", row.iconEdge, "CENTER", 0, 0)
	row.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)

	local textX = 8 + 26 + 8 + 28 + 8
	local rightW = 160
	local width = LIST_W - 8
	row.name = Text(row, "GameFontNormal")
	row.name:SetPoint("TOPLEFT", textX, -5)
	row.name:SetWidth(width - textX - rightW - 16)
	row.src = Text(row, "GameFontHighlightSmall")
	row.src:SetPoint("BOTTOMLEFT", textX, 5)
	row.src:SetWidth(width - textX - 76)
	row.src:SetTextColor(0.6, 0.6, 0.64)

	row.rank = Text(row, "GameFontHighlightSmall", "RIGHT")
	row.rank:SetPoint("TOPRIGHT", -8, -6)
	row.rank:SetWidth(rightW)
	row.state = Text(row, "GameFontHighlightSmall", "RIGHT")
	row.state:SetPoint("BOTTOMRIGHT", -8, 5)
	row.state:SetWidth(64)

	row:SetScript("OnEnter", RowEnter)
	row:SetScript("OnLeave", TipLeave)
	row:SetScript("OnClick", RowClick)
	return row
end

local function FillRow(row, e, slot)
	local item = ns.data.items[e.id]
	local quality = ns.QUALITY[item and item.q or 1] or "ffffff"
	row.id = e.id
	row.num:SetText(e.pos)
	row.num:SetTextColor(Hex(ns.PosColor(e.pos)))
	if e.pos <= 3 then
		local r, g, b = Hex(ns.PosColor(e.pos))
		row.badge:SetColorTexture(r, g, b, 0.16)
	else
		row.badge:SetColorTexture(0, 0, 0, 0.35)
	end
	row.icon:SetTexture("Interface\\Icons\\" .. (item and item.i or "inv_misc_questionmark"))
	row.iconEdge:SetColorTexture(Hex(quality))
	local name = ("|cff%s%s|r"):format(quality, item and item.n or ("item " .. e.id))
	if e.note and e.note ~= "" then
		name = name .. "  |cff8a8a92" .. e.note .. "|r"
	end
	row.name:SetText(name)
	row.src:SetText(e.src)
	row.rank:SetText(("|cff%s%s|r"):format(RankColor(e.rank), e.rank))
	if IsWorn(slot, e.id) then
		row.state:SetText("|cff55d16aequipped|r")
		row.mark:Show()
		row.bg:SetColorTexture(0.33, 0.82, 0.42, 0.07)
	else
		row.mark:Hide()
		row.bg:SetColorTexture(1, 1, 1, 0.025)
		row.state:SetText(IsOwned(e.id) and "|cff6fb3ffin bags|r" or "")
	end
	row:Show()
end

-- Slot buttons --------------------------------------------------------------

local function CurrentSpec()
	return ns.SpecByKey(ns.db.spec[ns.class])
end

local function CreateSlotButton(parent, i)
	local b = CreateFrame("Button", nil, parent)
	b:SetSize(LEFT_W, SLOT_H)
	b:SetPoint("TOPLEFT", 0, -(i - 1) * SLOT_H)

	b.sel = Fill(b, "BACKGROUND", 1, 0.82, 0, 0.1)
	b.sel:SetPoint("TOPLEFT", 0, -1)
	b.sel:SetPoint("BOTTOMRIGHT", 0, 1)
	b.bar = Fill(b, "ARTWORK", 1, 0.82, 0, 1)
	b.bar:SetPoint("TOPLEFT", 0, -1)
	b.bar:SetPoint("BOTTOMLEFT", 0, 1)
	b.bar:SetWidth(2)
	local hl = b:CreateTexture(nil, "HIGHLIGHT")
	hl:SetColorTexture(1, 1, 1, 0.05)
	hl:SetAllPoints(b.sel)

	b.iconEdge = Fill(b, "ARTWORK", 0, 0, 0, 1)
	b.iconEdge:SetSize(22, 22)
	b.iconEdge:SetPoint("LEFT", 8, 0)
	b.icon = b:CreateTexture(nil, "OVERLAY")
	b.icon:SetSize(20, 20)
	b.icon:SetPoint("CENTER", b.iconEdge, "CENTER", 0, 0)
	b.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)

	b.label = Text(b, "GameFontHighlight")
	b.label:SetPoint("LEFT", b.iconEdge, "RIGHT", 8, 0)
	b.status = Text(b, "GameFontHighlightSmall", "RIGHT")
	b.status:SetPoint("RIGHT", -8, 0)

	b:SetScript("OnClick", function(self)
		ns.db.slot[CurrentSpec().key] = self.index
		offset = 0
		ns.Refresh()
	end)
	b.index = i
	return b
end

local function FillSlotButton(b, slot, selected)
	local texture = GetInventoryItemTexture("player", slot.inv[1])
	if texture then
		b.icon:SetTexture(texture)
	else
		b.icon:SetColorTexture(0.12, 0.12, 0.14, 1)
	end
	b.label:SetText(slot.label)
	if selected then
		b.label:SetTextColor(GOLD[1], GOLD[2], GOLD[3])
	else
		b.label:SetTextColor(0.86, 0.86, 0.9)
	end
	b.status:SetText(SlotStatus(slot))
	b.sel:SetShown(selected)
	b.bar:SetShown(selected)
	b:Show()
end

-- Header controls -----------------------------------------------------------

local function CreateTab(parent, spec)
	local tab = CreateFrame("Button", nil, parent)
	tab.text = Text(tab, "GameFontNormal", "CENTER")
	tab.text:SetPoint("CENTER", 0, 0)
	tab.text:SetText(spec.name)
	tab:SetSize(tab.text:GetStringWidth() + 24, 26)
	tab.line = Fill(tab, "ARTWORK", 1, 0.82, 0, 1)
	tab.line:SetPoint("BOTTOMLEFT", 6, 0)
	tab.line:SetPoint("BOTTOMRIGHT", -6, 0)
	tab.line:SetHeight(2)
	local hl = tab:CreateTexture(nil, "HIGHLIGHT")
	hl:SetColorTexture(1, 1, 1, 0.05)
	hl:SetAllPoints()
	tab.key = spec.key
	tab:SetScript("OnClick", function(self)
		ns.db.spec[ns.class] = self.key
		offset = 0
		ns.Refresh()
	end)
	return tab
end

-- the phase picker: a boxed button that opens a short menu under itself
local function CreatePhasePicker(parent)
	local pick = CreateFrame("Button", nil, parent)
	pick:SetSize(118, 24)
	Fill(pick, "BACKGROUND", 0, 0, 0, 0.35):SetAllPoints()
	Outline(pick, 1, 1, 1, 0.14)
	local hl = pick:CreateTexture(nil, "HIGHLIGHT")
	hl:SetColorTexture(1, 1, 1, 0.06)
	hl:SetAllPoints()
	pick.text = Text(pick, "GameFontHighlightSmall")
	pick.text:SetPoint("LEFT", 9, 0)
	pick.caret = Text(pick, "GameFontHighlightSmall", "RIGHT")
	pick.caret:SetPoint("RIGHT", -8, 1)
	pick.caret:SetText("v")
	pick.caret:SetTextColor(0.55, 0.55, 0.6)

	local menu = CreateFrame("Frame", nil, pick)
	menu:SetFrameStrata("DIALOG")
	menu:SetSize(118, #ns.PHASES * 24 + 2)
	menu:SetPoint("TOPRIGHT", pick, "BOTTOMRIGHT", 0, -2)
	menu:EnableMouse(true)
	Fill(menu, "BACKGROUND", 0.07, 0.07, 0.085, 1):SetAllPoints()
	Outline(menu, 0, 0, 0, 1)
	menu.items = {}
	for i, phase in ipairs(ns.PHASES) do
		local item = CreateFrame("Button", nil, menu)
		item:SetSize(116, 24)
		item:SetPoint("TOPLEFT", 1, -1 - (i - 1) * 24)
		local ihl = item:CreateTexture(nil, "HIGHLIGHT")
		ihl:SetColorTexture(1, 0.82, 0, 0.12)
		ihl:SetAllPoints()
		item.text = Text(item, "GameFontHighlightSmall")
		item.text:SetPoint("LEFT", 9, 0)
		item.text:SetText(phase.name)
		item.id = phase.id
		item:SetScript("OnClick", function(self)
			menu:Hide()
			offset = 0
			ns.SetPhase(self.id)
		end)
		menu.items[i] = item
	end
	menu:Hide()
	pick.menu = menu
	pick:SetScript("OnClick", function()
		menu:SetShown(not menu:IsShown())
	end)
	return pick
end

-- Window --------------------------------------------------------------------

local function SavePosition(self)
	self:StopMovingOrSizing()
	local point, _, relative, x, y = self:GetPoint(1)
	ns.db.pos = { point, relative, x, y }
end

local function Create()
	frame = CreateFrame("Frame", "ForeverBisListsFrame", UIParent)
	frame:SetSize(W, H)
	frame:SetFrameStrata("HIGH")
	frame:SetToplevel(true)
	frame:SetClampedToScreen(true)
	frame:EnableMouse(true)
	frame:SetMovable(true)
	local pos = ns.db.pos
	if type(pos) == "table" and pos[1] then
		frame:SetPoint(pos[1], UIParent, pos[2] or pos[1], pos[3] or 0, pos[4] or 0)
	else
		frame:SetPoint("CENTER")
	end
	Fill(frame, "BACKGROUND", 0.055, 0.055, 0.065, 0.97):SetAllPoints()
	Outline(frame, 0, 0, 0, 1)
	if UISpecialFrames then
		table.insert(UISpecialFrames, "ForeverBisListsFrame") -- Escape closes it
	end

	-- header: title, tabs, phase, close
	local head = CreateFrame("Frame", nil, frame)
	head:SetPoint("TOPLEFT")
	head:SetPoint("TOPRIGHT")
	head:SetHeight(HEAD_H)
	head:EnableMouse(true)
	head:RegisterForDrag("LeftButton")
	head:SetScript("OnDragStart", function() frame:StartMoving() end)
	head:SetScript("OnDragStop", function() SavePosition(frame) end)
	Fill(head, "BACKGROUND", 1, 1, 1, 0.03):SetAllPoints()
	local rule = Fill(head, "BORDER", 0, 0, 0, 1)
	rule:SetPoint("BOTTOMLEFT")
	rule:SetPoint("BOTTOMRIGHT")
	Thin(rule)

	local title = Text(head, "GameFontNormalLarge")
	title:SetPoint("LEFT", PAD + 2, 0)
	title:SetText("BiS Lists")
	title:SetTextColor(GOLD[1], GOLD[2], GOLD[3])

	-- Four long tab names (a spec the guide splits into two builds) must stop short of the phase
	-- picker: the tabs then give up some of the space around their names.
	local first = PAD + 2 + title:GetStringWidth() + 20
	local room = W - first - 171 -- close button 9 + 26, gap 8, phase picker 118, gap 10
	local total = 0
	for i, spec in ipairs(ns.specs) do
		tabs[i] = CreateTab(head, spec)
		total = total + tabs[i]:GetWidth() + 2
	end
	local trim = total > room and math.min(14, math.ceil((total - room) / #tabs)) or 0
	local x = first
	for _, tab in ipairs(tabs) do
		tab:SetWidth(tab:GetWidth() - trim)
		tab:SetPoint("LEFT", x, 0)
		x = x + tab:GetWidth() + 2
	end

	local close = CreateFrame("Button", nil, head)
	close:SetSize(26, 26)
	close:SetPoint("RIGHT", -9, 0)
	close.text = Text(close, "GameFontNormalLarge", "CENTER")
	close.text:SetPoint("CENTER", 0, 1)
	close.text:SetText("x")
	close.text:SetTextColor(0.7, 0.7, 0.74)
	local closeHl = close:CreateTexture(nil, "HIGHLIGHT")
	closeHl:SetColorTexture(1, 0.3, 0.3, 0.18)
	closeHl:SetAllPoints()
	close:SetScript("OnClick", function() frame:Hide() end)

	frame.phase = CreatePhasePicker(head)
	frame.phase:SetPoint("RIGHT", close, "LEFT", -8, 0)

	-- left: the slots
	local left = CreateFrame("Frame", nil, frame)
	left:SetPoint("TOPLEFT", PAD, -(HEAD_H + PAD))
	left:SetSize(LEFT_W, H - HEAD_H - FOOT_H - PAD)
	local most = 0
	for _, spec in ipairs(ns.specs) do
		most = math.max(most, #spec.slots)
	end
	for i = 1, most do
		slotButtons[i] = CreateSlotButton(left, i)
	end
	local divider = Fill(frame, "BORDER", 0, 0, 0, 1)
	divider:SetPoint("TOPLEFT", PAD + LEFT_W + PAD / 2, -HEAD_H)
	divider:SetPoint("BOTTOMLEFT", PAD + LEFT_W + PAD / 2, FOOT_H)
	Thin(divider, true)

	-- right: the list of the chosen slot
	local sub = CreateFrame("Frame", nil, frame)
	sub:SetPoint("TOPLEFT", PAD * 2 + LEFT_W, -(HEAD_H + 4))
	sub:SetSize(LIST_W, SUB_H)
	frame.slotTitle = Text(sub, "GameFontNormalLarge")
	frame.slotTitle:SetPoint("LEFT", 8, 0)
	frame.slotHint = Text(sub, "GameFontHighlightSmall", "RIGHT")
	frame.slotHint:SetPoint("RIGHT", -8, 0)
	frame.slotHint:SetTextColor(0.5, 0.5, 0.54)

	local list = CreateFrame("Frame", nil, frame)
	list:SetPoint("TOPLEFT", sub, "BOTTOMLEFT", 0, 0)
	list:SetSize(LIST_W, ROW_H * MAX_ROWS)
	list:EnableMouseWheel(true)
	list:SetScript("OnMouseWheel", function(_, delta)
		offset = offset - delta * 2
		ns.Refresh()
	end)
	for i = 1, MAX_ROWS do
		rows[i] = CreateRow(list, i)
	end
	-- a thin bar on the right edge shows where you are in a long list
	frame.track = Fill(list, "ARTWORK", 1, 1, 1, 0.04)
	frame.track:SetPoint("TOPRIGHT", 0, -1)
	frame.track:SetPoint("BOTTOMRIGHT", 0, 1)
	frame.track:SetWidth(3)
	frame.thumb = Fill(list, "OVERLAY", 1, 0.82, 0, 0.55)
	frame.thumb:SetWidth(3)
	frame.list = list

	-- footer: where the lists come from, the tooltip switch
	local foot = CreateFrame("Frame", nil, frame)
	foot:SetPoint("BOTTOMLEFT")
	foot:SetPoint("BOTTOMRIGHT")
	foot:SetHeight(FOOT_H)
	Fill(foot, "BACKGROUND", 1, 1, 1, 0.03):SetAllPoints()
	local footRule = Fill(foot, "BORDER", 0, 0, 0, 1)
	footRule:SetPoint("TOPLEFT")
	footRule:SetPoint("TOPRIGHT")
	Thin(footRule)
	frame.source = Text(foot, "GameFontHighlightSmall")
	frame.source:SetPoint("LEFT", PAD + 2, 0)
	frame.source:SetTextColor(0.5, 0.5, 0.54)

	local toggle = CreateFrame("Button", nil, foot)
	toggle:SetSize(230, FOOT_H - 6)
	toggle:SetPoint("RIGHT", -PAD, 0)
	toggle.text = Text(toggle, "GameFontHighlightSmall", "RIGHT")
	toggle.text:SetPoint("RIGHT", -2, 0)
	local toggleHl = toggle:CreateTexture(nil, "HIGHLIGHT")
	toggleHl:SetColorTexture(1, 1, 1, 0.05)
	toggleHl:SetAllPoints()
	toggle:SetScript("OnClick", function()
		ns.db.tooltipAll = not ns.db.tooltipAll
		ns.Refresh()
	end)
	frame.toggle = toggle

	frame:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")
	frame:RegisterEvent("BAG_UPDATE_DELAYED")
	frame:SetScript("OnEvent", function() ns.Refresh() end)
	frame:SetScript("OnShow", function() ns.Refresh() end)
	frame:SetScript("OnHide", function() frame.phase.menu:Hide() end)
	frame:Hide()
end

function ns.Refresh()
	if not frame or not frame:IsShown() then
		return
	end
	local db = ns.db
	local spec = CurrentSpec()
	db.spec[ns.class] = spec.key

	for _, tab in ipairs(tabs) do
		local on = tab.key == spec.key
		tab.line:SetShown(on)
		if on then
			tab.text:SetTextColor(GOLD[1], GOLD[2], GOLD[3])
		else
			tab.text:SetTextColor(0.62, 0.62, 0.66)
		end
	end
	frame.phase.text:SetText(ns.PhaseName())
	for _, item in ipairs(frame.phase.menu.items) do
		if item.id == (db.phase or 0) then
			item.text:SetTextColor(GOLD[1], GOLD[2], GOLD[3])
		else
			item.text:SetTextColor(0.86, 0.86, 0.9)
		end
	end

	local chosen = db.slot[spec.key] or 1
	if type(chosen) ~= "number" or chosen < 1 or chosen > #spec.slots then
		chosen = 1
	end
	db.slot[spec.key] = chosen
	for i, b in ipairs(slotButtons) do
		local slot = spec.slots[i]
		if slot then
			FillSlotButton(b, slot, i == chosen)
		else
			b:Hide()
		end
	end

	local slot = spec.slots[chosen]
	local list = slot.list or {}
	local last = math.max(0, #list - MAX_ROWS)
	if offset > last then
		offset = last
	end
	if offset < 0 then
		offset = 0
	end
	for i = 1, MAX_ROWS do
		local e = list[i + offset]
		if e then
			FillRow(rows[i], e, slot)
		else
			rows[i].id = nil
			rows[i]:Hide()
		end
	end

	local scrolls = #list > MAX_ROWS
	frame.track:SetShown(scrolls)
	frame.thumb:SetShown(scrolls)
	if scrolls then
		local full = ROW_H * MAX_ROWS - 2
		frame.thumb:ClearAllPoints()
		frame.thumb:SetHeight(full * MAX_ROWS / #list)
		frame.thumb:SetPoint("TOPRIGHT", frame.list, "TOPRIGHT", 0, -1 - full * offset / #list)
	end

	frame.slotTitle:SetText(("%s |cff7f7f86%s, %s|r"):format(slot.label, spec.name, ns.PhaseName()))
	if scrolls then
		frame.slotHint:SetText(("%d-%d of %d, scroll for more"):format(offset + 1, math.min(#list, offset + MAX_ROWS), #list))
	elseif (db.phase or 0) > 0 and spec.raidRows == 0 then
		frame.slotHint:SetText("The guide lists no raid loot yet")
	else
		frame.slotHint:SetText("Shift-click links an item")
	end
	frame.source:SetText(("Wowhead %s guide, updated %s"):format(spec.name, spec.modified or "?"))
	frame.toggle.text:SetText("Tooltip shows: " .. (db.tooltipAll and "|cffffd100every listed item|r" or "|cffffd100top 3 and BiS|r"))
end

-- Opens or closes the window; with show = true it only opens.
function ns.Toggle(show)
	if not ns.db or not ns.specs then
		return
	end
	if #ns.specs == 0 then
		print("|cffffd100BiS Lists|r: no list for your class yet.")
		return
	end
	if not frame then
		Create()
	end
	if frame:IsShown() and not show then
		frame:Hide()
	else
		frame:Show()
		ns.Refresh()
	end
end
