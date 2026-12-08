-- Runs every "*.spec" ModuleScript in this folder when ServerScriptService has
-- attribute RunTests = true, or in Studio. Each spec returns function(t).
local RunService = game:GetService("RunService")
local ServerScriptService = game:GetService("ServerScriptService")

if not (ServerScriptService:GetAttribute("RunTests") == true or RunService:IsStudio()) then
	return
end

local passed, failed = 0, 0
local t = {}

function t.eq(a, b, msg)
	if a ~= b then
		error((msg or "eq") .. ": expected " .. tostring(b) .. ", got " .. tostring(a), 2)
	end
end

function t.ok(v, msg)
	if not v then
		error(msg or "expected a true value", 2)
	end
end

function t.test(name, fn)
	local ok, err = pcall(fn)
	if ok then
		passed = passed + 1
		print("PASS " .. name)
	else
		failed = failed + 1
		warn("FAIL " .. name .. ": " .. tostring(err))
	end
	task.wait() -- let the server breathe between tests (perft is heavy)
end

for _, child in ipairs(script.Parent:GetChildren()) do
	if child:IsA("ModuleScript") and child.Name:sub(-5) == ".spec" then
		local ok, spec = pcall(require, child)
		if ok and type(spec) == "function" then
			spec(t)
		else
			failed = failed + 1
			warn("FAIL loading " .. child.Name .. ": " .. tostring(spec))
		end
	end
end

print(string.format("Tests: %d passed, %d failed", passed, failed))
