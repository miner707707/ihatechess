-- Cosmetics for coins (server-side ownership) and title equipping.
-- Robux plumbing (ProcessReceipt) exists but stays OFF while every product id is 0.
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)

local RECEIPTS_KEPT = 50 -- ponytail: receipt ids remembered per profile for dedupe

local Shop = {}

local function item(id)
	for _, c in ipairs(Config.Cosmetics) do
		if c.id == id then
			return c
		end
	end
	return nil
end

local function owns(profile, c)
	return c.price == 0 or profile.owned[c.id] == true
end

-- Returns ok, message.
function Shop.buy(profile, itemId)
	local c = item(itemId)
	if not c then
		return false, "Unknown item"
	end
	if owns(profile, c) then
		return false, "Already owned"
	end
	if profile.coins < c.price then
		return false, "Not enough coins"
	end
	profile.coins = profile.coins - c.price
	profile.owned[c.id] = true
	profile.equipped[c.kind] = c.id
	return true, "Bought " .. c.name
end

-- itemId may be a cosmetic or a Config.Titles id.
function Shop.equip(profile, itemId)
	local c = item(itemId)
	if c then
		if not owns(profile, c) then
			return false, "Not owned"
		end
		profile.equipped[c.kind] = c.id
		return true, "Equipped " .. c.name
	end
	for _, t in ipairs(Config.Titles) do
		if t.id == itemId then
			if not profile.titles[t.id] then
				return false, "Title locked"
			end
			profile.title = t.id
			return true, "Title: " .. t.name
		end
	end
	return false, "Unknown item"
end

-- Owner sets robuxProductId on a Config.Cosmetics entry to sell it for Robux (see docs/SETUP.md).
-- deps: DataService, onGranted(player)
function Shop.initReceipts(deps)
	local byProduct = {}
	local any = false
	for _, c in ipairs(Config.Cosmetics) do
		if (c.robuxProductId or 0) ~= 0 then
			byProduct[c.robuxProductId] = c
			any = true
		end
	end
	if not any then
		return -- payments disabled
	end
	MarketplaceService.ProcessReceipt = function(info)
		local player = Players:GetPlayerByUserId(info.PlayerId)
		local profile = player and deps.DataService.get(player)
		local c = byProduct[info.ProductId]
		if not profile or not c or deps.DataService.isTemporary(player) then
			return Enum.ProductPurchaseDecision.NotProcessedYet
		end
		for _, r in ipairs(profile.receipts) do
			if r == info.PurchaseId then
				return Enum.ProductPurchaseDecision.PurchaseGranted
			end
		end
		profile.owned[c.id] = true
		table.insert(profile.receipts, info.PurchaseId)
		while #profile.receipts > RECEIPTS_KEPT do
			table.remove(profile.receipts, 1)
		end
		if not deps.DataService.save(player.UserId, false) then
			return Enum.ProductPurchaseDecision.NotProcessedYet
		end
		deps.onGranted(player)
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end
end

return Shop
