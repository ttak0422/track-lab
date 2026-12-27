-- Run with -u NONE -i NONE -n. Never read or set the host clipboard.
local tmp = vim.fn.tempname()
local root = tmp .. "/vault with spaces"
local cli = vim.fn.exepath("track")
assert(cli ~= "", "Track v1 must be on PATH")
vim.fn.mkdir(tmp, "p", 448)
for key in pairs(vim.fn.environ()) do
  if key:match("^TRACK_") then vim.env[key] = nil end
end
vim.env.HOME = tmp
vim.env.TRACK_CONFIG = tmp .. "/config.yaml"
vim.env.TRACK_VAULT = tmp .. "/wrong-vault"
vim.env.TRACK_CACHE_DIR = tmp .. "/cache"
local function track(vault, ...)
  local r = vim.system({ cli, ... }, { env = { TRACK_VAULT = vault } }):wait()
  assert(r.code == 0, r.stderr .. r.stdout)
  return vim.json.decode(r.stdout)
end

local clipboard
local function copy(lines) clipboard = lines[1] end
local function paste() return { { clipboard or "" }, "v" } end
vim.g.clipboard = {
  name = "in-memory",
  copy = { ["+"] = copy, ["*"] = copy },
  paste = { ["+"] = paste, ["*"] = paste },
  cache_enabled = 0,
}
local notice, level
vim.notify = function(msg, severity) notice, level = msg, severity end
local function select_text(keys)
  vim.cmd("normal! " .. keys)
  vim.cmd("normal! \027")
end
local function execute(command, expected)
  notice, level = nil, nil
  local prev, prev_a = clipboard, vim.fn.getreg("a")
  vim.cmd(command)
  if expected then
    assert(level == vim.log.levels.ERROR and notice:find(expected, 1, true), tostring(notice))
    assert(clipboard == prev and vim.fn.getreg("a") == prev_a, "failed copy changed a register")
  else
    assert(not level and notice:find("copied", 1, true), tostring(notice))
  end
end
local function verify(payload, id, raw, start, text)
  local d = vim.json.decode(payload)
  assert(vim.tbl_count(d) == 5 and d.note_id == tonumber(id), payload)
  assert(d.content_hash == vim.fn.sha256(raw), payload)
  assert(d.quote == text and d.start == start and d["end"] == start + #text, payload)
  assert(raw:sub(d.start + 1, d["end"]) == text, payload)
end

local ok, err = xpcall(function()
  dofile("tools/nvim-quote/plugin/track_quote.lua")
  local id = "1798047776123"
  local text = "非公開の行\n採用する。採用する\n😀é!\n"
  for _, vault in ipairs({ root, vim.env.TRACK_VAULT }) do
    track(vault, "init")
    track(vault, "new", "--id", id, "--kind", "page", "--title", "Private title",
      "--body", vault == root and text or "Unrelated page")
  end
  local path = root .. "/page/" .. id .. ".md"
  local alias = tmp .. "/Alias.md"
  assert(vim.uv.fs_symlink(path, alias))
  vim.cmd.edit(vim.fn.fnameescape(alias))
  select_text("2G$v3h")
  execute("'<,'>TrackQuote")
  verify(clipboard, id, text, #"非公開の行\n採用する。", "採用する")
  assert(not clipboard:find("非公開の行", 1, true) and not clipboard:find(tmp, 1, true))
  local first = clipboard

  -- A Visual line on a closed fold includes text the user cannot see.
  vim.wo.foldmethod = "manual"
  vim.cmd("1,3fold")
  assert(vim.fn.foldclosed(2) == 1)
  select_text("2G0V")
  execute("'<,'>TrackQuote", "closed fold")
  vim.cmd("normal! zR")
  select_text("2G0V")
  execute("'<,'>TrackQuote a")
  verify(vim.fn.getreg("a"), id, text, #"非公開の行\n", "採用する。採用する")
  vim.cmd("normal! zE")

  select_text("3G0lv2G0")
  execute("'<,'>TrackQuote a")
  verify(vim.fn.getreg("a"), id, text, #"非公開の行\n", "採用する。採用する\n😀é")
  assert(clipboard == first)
  vim.o.selection = "exclusive"
  select_text("2G0v4l")
  execute("'<,'>TrackQuote a")
  verify(vim.fn.getreg("a"), id, text, #"非公開の行\n", "採用する")
  vim.o.selection = "inclusive"
  select_text("gg0\022j")
  execute("'<,'>TrackQuote", "Visual mode")
  execute("TrackQuote", "Visual mode")
  select_text("gg0vl")
  execute("'<,'>TrackQuote A", "lowercase register")
  vim.api.nvim_buf_set_lines(0, 2, 3, false, { "Draft" })
  execute("'<,'>TrackQuote", "unmodified")
  vim.cmd("edit!")
  select_text("gg0vl")
  vim.fn.writefile({ "External edit" }, path)
  execute("'<,'>TrackQuote", "differs")
  vim.fn.delete(path)
  execute("'<,'>TrackQuote", "Track page or record")
  vim.fn.writefile(vim.split(text, "\n", { plain = true }), path, "b")

  local record = track(root, "new", "--kind", "record", "--title", "CRLF test", "--body", "A\nB\nC")
  local record_id = assert(record.path:match("/record/(%d+)%.md$"))
  vim.fn.writefile({ "A\r", "B\r", "C\r" }, record.path)
  vim.cmd.edit(vim.fn.fnameescape(record.path))
  assert(vim.bo.fileformat == "dos")
  select_text("2G0Vj")
  execute("'<,'>TrackQuote")
  verify(clipboard, record_id, "A\r\nB\r\nC\r\n", 3, "B\r\nC")
  assert(not vim.bo.modified)
  vim.fn.writefile({ "Text", "", "Next" }, record.path, "b")
  vim.cmd("edit!")
  assert(not vim.bo.endofline)
  select_text("2G0V")
  execute("'<,'>TrackQuote", "empty selection")
  select_text("2G0Vj")
  execute("'<,'>TrackQuote a")
  verify(vim.fn.getreg("a"), record_id, "Text\n\nNext", 5, "\nNext")

  -- A comment created from the copied bytes must refer to the second occurrence.
  local line = "採用する。\n"
  local duplicate = track(root, "new", "--kind", "page", "--title", "Repeated", "--body", line .. line)
  vim.cmd.edit(vim.fn.fnameescape(duplicate.path))
  select_text("2G0v3l")
  execute("'<,'>TrackQuote a")
  local payload = vim.fn.getreg("a")
  verify(payload, duplicate.id, line .. line, #line, "採用する")
  local d = vim.json.decode(payload)
  local note_id = ("%.0f"):format(d.note_id)
  local result = track(root, "comment", "add", "--id", note_id,
    "--start", tostring(d.start), "--end", tostring(d["end"]), "--etag", d.content_hash:sub(1, 32),
    "--expect", "0", "--operation", "quote-test", "--body", "Check the second occurrence")
  local passage = result.threads[1].passage
  assert(passage.start == d.start and passage["end"] == d["end"] and passage.quote == d.quote)
  assert(passage.repeated_context == true, "test requires Track with repeated-context detection")
  track(root, "update", "--id", note_id, "--body", line)
  execute("'<,'>TrackQuote a", "differs")
  assert(vim.fn.getreg("a") == payload)
end, debug.traceback)
vim.fn.delete(tmp, "rf")
assert(ok, err)
print("TrackQuote passed")
