-- Optional, standalone bridge from a Visual selection to Track's cite contract.
if vim.g.loaded_track_lab_quote then return end
vim.g.loaded_track_lab_quote = true

local function source()
  local path = vim.uv.fs_realpath(vim.api.nvim_buf_get_name(0))
  local root, kind, id
  if path then root, kind, id = path:match("^(.*)/([^/]+)/(%d+)%.md$") end
  if not root or (kind ~= "page" and kind ~= "record" and kind ~= "note")
    or vim.fn.isdirectory(root .. "/.track") ~= 1 then
    error("open a Track page or record")
  end
  return root, id
end

local function selection(opts)
  local a, b = vim.fn.getpos("'<"), vim.fn.getpos("'>")
  local mode = vim.fn.visualmode()
  if opts.range == 0 or opts.line1 ~= a[2] or opts.line2 ~= b[2]
    or (mode ~= "v" and mode ~= "V") then
    error("select text in characterwise or linewise Visual mode")
  end
  -- A single visible fold can stand for the entire document in a diff window.
  if vim.wo.foldenable then
    for line = opts.line1, opts.line2 do
      if vim.fn.foldclosed(line) ~= -1 then
        error("selection contains a closed fold, open it and select the text again")
      end
    end
  end
  local region = { type = mode, exclusive = vim.o.selection == "exclusive" }
  local positions = vim.fn.getregionpos(a, b, region)
  local eol = vim.bo.fileformat == "dos" and "\r\n" or "\n"
  local quote = table.concat(vim.fn.getregion(a, b, region), eol)
  if #positions == 0 or not quote:find("%S") then error("empty selection") end
  local first = positions[1][1]
  -- getregionpos uses column zero for an empty line.
  local start = vim.fn.line2byte(first[2]) - 1 + math.max(first[3] - 1, 0)
  local body = table.concat(vim.api.nvim_buf_get_lines(0, 0, -1, false), eol)
    .. (vim.bo.endofline and eol or "")
  if first[4] ~= 0 or body:sub(start + 1, start + #quote) ~= quote then
    error("selection does not map to source bytes")
  end
  return body, quote, start
end

local function copy(opts)
  local reg = opts.args == "" and "+" or opts.args
  if not reg:match("^[a-z+]$") then error("use a lowercase register or +") end
  if vim.bo.buftype ~= "" or vim.bo.modified or vim.bo.binary or vim.bo.bomb
    or vim.bo.fileformat == "mac" or (vim.bo.fileencoding ~= "" and vim.bo.fileencoding ~= "utf-8") then
    error("use an unmodified UTF-8 file without a BOM")
  end
  local root, id = source()
  local body, quote, start = selection(opts)
  -- Choose the vault by the canonical file, even for a title symlink.
  local result = vim.system({ "track", "cite", "--id", id }, {
    env = { TRACK_VAULT = root },
    timeout = 5000,
  }):wait()
  if result.code ~= 0 then error("track cite failed for the selected note") end
  local doc = vim.json.decode(result.stdout)
  if doc.pinned ~= false or type(doc.note_id) ~= "number" or doc.note_id > 9007199254740991
    or ("%.0f"):format(doc.note_id) ~= id
    or doc.body ~= body or doc.content_hash ~= vim.fn.sha256(body) then
    error("saved note differs from the buffer or its ID cannot be represented exactly")
  end
  if reg == "+" and vim.fn.has("clipboard") == 0 then
    error("clipboard unavailable, use :'<,'>TrackQuote a for register a")
  end
  local payload = vim.json.encode({
    note_id = doc.note_id,
    content_hash = doc.content_hash,
    quote = quote,
    start = start,
    ["end"] = start + #quote,
  })
  if vim.fn.setreg(reg, payload, "v") ~= 0 then error("could not write the register") end
  vim.notify("Track quote copied to register " .. reg)
end

vim.api.nvim_create_user_command("TrackQuote", function(opts)
  local ok, err = pcall(copy, opts)
  if not ok then vim.notify("TrackQuote: " .. tostring(err), vim.log.levels.ERROR) end
end, { range = true, nargs = "?", desc = "Copy a Track selection with its note ID and body hash" })
