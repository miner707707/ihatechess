-- Runs the specs under a plain Lua 5.1 interpreter: lua5.1 roblox/tests/run_plain.lua
local dir = (arg and arg[0] or ""):match("^(.*)[/\\]") or "."
package.path = dir .. "/../src/shared/?.lua;" .. dir .. "/../src/shared/Chess/?.lua;" .. dir .. "/../src/server/?.lua;"
	.. package.path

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
		print("FAIL " .. name .. ": " .. tostring(err))
	end
end

-- ponytail: plain Lua cannot list a folder; add new spec files here.
for _, file in ipairs({ "Engine.spec.lua", "Elo.spec.lua", "Progression.spec.lua", "Reactions.spec.lua" }) do
	dofile(dir .. "/" .. file)(t)
end

print(string.format("Tests: %d passed, %d failed", passed, failed))
os.exit(failed == 0 and 0 or 1)
