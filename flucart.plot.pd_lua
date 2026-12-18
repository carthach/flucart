-- flucart.plot: 2D timbre-space display for flucart (an AI-made port of CataRT to Pd).
--
-- Replaces imubu's scatterplot. Draws the corpus from the per-column arrays
-- that [fluid.dataset] writes with "tobuffer" (<prefix>-0 .. <prefix>-N, one
-- array per descriptor, one frame per segment, already normalised to 0..1),
-- and outputs the mouse position in that normalised space so [fluid.kdtree]
-- can find the nearest segment.
--
-- args:     [flucart.plot <width> <height> <array-prefix> <receive> <send>]
--           (receive/send are optional; with them the plot needs no cords)
-- messages: refresh <npoints>   re-read the arrays (after analysis)
--           xcol/ycol/ccol/scol <descriptor index>   (-1 = none for ccol/scol)
--           names <sym> ...     descriptor names, for the labels
--           view <0|1>          0: min..max  1: robust (2nd..98th percentile)
--           select <index>      highlight a segment (-1 = none)
--           selinfo <file>      show the selected segment's raw values, read
--                               from the array <prefix>_sel (one per column)
--           clickmode <0|1>     0: select on hover, 1: only while mouse is down
--           radius <0..1>       draw the kdtree search radius around the cursor
--           size <w> <h>
-- outlet:   list x y (normalised descriptor space), when no send name is given

local plot = pd.Class:new():register("flucart.plot")

local PAD = 12    -- keep points at the edges fully visible
local TOP = 22    -- legend strip
local BOTTOM = 20 -- selection read-out strip

local function clamp(v, lo, hi)
  if v ~= v then return lo end -- NaN
  if v < lo then return lo end
  if v > hi then return hi end
  return v
end

local function fmt(v)
  if type(v) ~= "number" then return "?" end
  if math.abs(v) >= 100 then return string.format("%.0f", v) end
  return string.format("%.3g", v)
end

-- viridis-like colour ramp, t in 0..1
local ramp = {
  {68, 1, 84}, {59, 82, 139}, {33, 145, 140}, {94, 201, 98}, {253, 231, 37}
}
local function colour(t)
  t = clamp(t, 0, 1) * (#ramp - 1)
  local i = math.floor(t)
  if i >= #ramp - 1 then return ramp[#ramp] end
  local f = t - i
  local a, b = ramp[i + 1], ramp[i + 2]
  return {a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3] + (b[3] - a[3]) * f}
end

function plot:initialize(sel, atoms)
  local w = type(atoms[1]) == "number" and atoms[1] or 520
  local h = type(atoms[2]) == "number" and atoms[2] or 520
  self.prefix = type(atoms[3]) == "string" and atoms[3] or "fc_plot"
  self.recv = type(atoms[4]) == "string" and atoms[4] or nil
  self.send = type(atoms[5]) == "string" and atoms[5] or nil
  self.inlets = self.recv and 0 or 1
  self.outlets = self.send and 0 or 1
  self.xcol, self.ycol, self.ccol, self.scol = 4, 6, 8, -1
  self.names = {}
  self.n = 0
  self.cols = {}      -- cached columns: cols[c] = {values..., lo=, hi=}
  self.view = 0
  self.sel = -1
  self.selname = nil
  self.clickmode = 0
  self.radius = 0
  self.mouse = nil    -- last cursor position in pixels
  self:set_size(w, h)
  return true
end

function plot:postinitialize()
  if self.recv then
    self.receiver = pd.Receive:new():register(self, self.recv, "on_receive")
  end
end

function plot:on_receive(sel, atoms)
  local f = self["in_1_" .. sel]
  if f then f(self, atoms) end
end

-- plot area in pixels: x0, y0, width, height
function plot:area()
  local w, h = self:get_size()
  return PAD, TOP + PAD, w - 2 * PAD, h - TOP - BOTTOM - 2 * PAD
end

-- read one descriptor column from its Pd array, with its display range
function plot:load_column(c)
  if c == nil or c < 0 then return nil end
  if self.cols[c] then return self.cols[c] end
  local t = pd.Table:new():sync(self.prefix .. "-" .. math.floor(c))
  if not t then return nil end
  local n = math.min(self.n, t:length())
  local col = {}
  for i = 0, n - 1 do col[i + 1] = t:get(i) end
  col.lo, col.hi = 0, 1
  if self.view == 1 and n > 2 then
    local s = {}
    for i = 1, n do s[i] = col[i] end
    table.sort(s)
    col.lo = s[math.max(1, math.floor(n * 0.02 + 0.5))]
    col.hi = s[math.min(n, math.ceil(n * 0.98))]
    if col.hi - col.lo < 1e-9 then col.lo, col.hi = 0, 1 end
  end
  self.cols[c] = col
  return col
end

-- normalised dataset value -> 0..1 display position (and back)
local function fwd(col, v) return clamp((v - col.lo) / (col.hi - col.lo), 0, 1) end
local function inv(col, t) return col.lo + t * (col.hi - col.lo) end

function plot:to_px(xs, ys, i)
  local x0, y0, aw, ah = self:area()
  return x0 + fwd(xs, xs[i]) * aw, y0 + (1 - fwd(ys, ys[i])) * ah
end

function plot:in_1_refresh(atoms)
  if type(atoms[1]) == "number" then self.n = math.max(0, math.floor(atoms[1])) end
  self.cols = {}
  self.sel = -1
  self.selname = nil
  self:repaint()
end

function plot:in_1_view(atoms) self.view = atoms[1]; self.cols = {}; self:repaint() end
function plot:in_1_xcol(atoms) self.xcol = atoms[1]; self:repaint() end
function plot:in_1_ycol(atoms) self.ycol = atoms[1]; self:repaint() end
function plot:in_1_ccol(atoms) self.ccol = atoms[1]; self:repaint() end
function plot:in_1_scol(atoms) self.scol = atoms[1]; self:repaint() end
function plot:in_1_names(atoms) self.names = atoms; self:repaint() end
function plot:in_1_clickmode(atoms) self.clickmode = atoms[1] end
function plot:in_1_radius(atoms) self.radius = atoms[1]; self:repaint(2) end
function plot:in_1_select(atoms)
  self.sel = atoms[1]
  if self.sel < 0 then self.selname = nil end
  self:repaint(2)
end
function plot:in_1_selinfo(atoms)
  local parts = {}
  for i, a in ipairs(atoms) do parts[i] = tostring(a) end
  self.selname = table.concat(parts, " ")
  local t = pd.Table:new():sync(self.prefix .. "_sel")
  self.selvals = {}
  if t then
    for i = 0, t:length() - 1 do self.selvals[i] = t:get(i) end
  end
  self:repaint(2)
end
function plot:in_1_size(atoms)
  self:set_size(atoms[1], atoms[2] or atoms[1])
  self:repaint()
end

function plot:name_of(c)
  local s = self.names[c + 1]
  if s == nil then return tostring(c) end
  return tostring(s)
end

function plot:emit(x, y)
  local x0, y0, aw, ah = self:area()
  self.mouse = {x, y}
  local xs, ys = self:load_column(self.xcol), self:load_column(self.ycol)
  local tx, ty = clamp((x - x0) / aw, 0, 1), clamp(1 - (y - y0) / ah, 0, 1)
  local xy = {xs and inv(xs, tx) or tx, ys and inv(ys, ty) or ty}
  if self.outlets > 0 then self:outlet(1, "list", xy) end
  if self.send then pd.send(self.send, "list", xy) end
  self:repaint(2)
end

function plot:mouse_down(x, y) self:emit(x, y) end
function plot:mouse_drag(x, y) self:emit(x, y) end
function plot:mouse_move(x, y)
  if self.clickmode == 0 then self:emit(x, y) end
end

-- layer 1: background, grid, legend and all points (redrawn on data/axis change)
function plot:paint(g)
  local w, h = self:get_size()
  local x0, y0, aw, ah = self:area()
  g:set_color(24, 24, 28)
  g:fill_all()
  g:set_color(55, 55, 62)
  for i = 0, 4 do
    g:draw_line(x0 + aw * i / 4, y0, x0 + aw * i / 4, y0 + ah, 1)
    g:draw_line(x0, y0 + ah * i / 4, x0 + aw, y0 + ah * i / 4, 1)
  end

  local xs, ys = self:load_column(self.xcol), self:load_column(self.ycol)
  if xs and ys then
    local cs, ss = self:load_column(self.ccol), self:load_column(self.scol)
    local n = math.min(#xs, #ys)
    for i = 1, n do
      local r = ss and (2 + fwd(ss, ss[i]) * 6) or 3
      local px, py = self:to_px(xs, ys, i)
      if cs then
        local c = colour(fwd(cs, cs[i]))
        g:set_color(c[1], c[2], c[3], 0.85)
      else
        g:set_color(110, 180, 255, 0.85)
      end
      g:fill_ellipse(px - r, py - r, 2 * r, 2 * r)
    end
  end

  g:set_color(36, 36, 42)
  g:fill_rect(0, 0, w, TOP)
  g:fill_rect(0, h - BOTTOM, w, BOTTOM)
  g:set_color(200, 200, 205)
  g:draw_text("x: " .. self:name_of(self.xcol) .. "   y: " .. self:name_of(self.ycol) ..
    (self.ccol >= 0 and ("   colour: " .. self:name_of(self.ccol)) or "") ..
    (self.scol >= 0 and ("   size: " .. self:name_of(self.scol)) or "") ..
    "   (" .. self.n .. " segments" .. (self.view == 1 and ", robust view" or "") .. ")",
    8, 5, w - 110, 12)
  if self.ccol >= 0 then
    local bx, bw = w - 96, 80
    for i = 0, bw - 1 do
      local c = colour(i / (bw - 1))
      g:set_color(c[1], c[2], c[3], 1)
      g:fill_rect(bx + i, 7, 1, 8)
    end
  end
end

-- layer 2: cursor, search radius, selected segment and its read-out
function plot:paint_layer_2(g)
  local w, h = self:get_size()
  local x0, y0, aw, ah = self:area()
  if self.mouse then
    local mx, my = self.mouse[1], self.mouse[2]
    g:set_color(255, 255, 255, 0.5)
    if self.radius > 0 then
      -- the radius is in normalised units: scale it by the current view
      local xs, ys = self:load_column(self.xcol), self:load_column(self.ycol)
      local rx = self.radius * aw / ((xs and (xs.hi - xs.lo)) or 1)
      local ry = self.radius * ah / ((ys and (ys.hi - ys.lo)) or 1)
      g:stroke_ellipse(mx - rx, my - ry, 2 * rx, 2 * ry, 1)
    end
    g:draw_line(mx - 6, my, mx + 6, my, 1)
    g:draw_line(mx, my - 6, mx, my + 6, 1)
  end
  if self.sel >= 0 then
    local xs, ys = self:load_column(self.xcol), self:load_column(self.ycol)
    local i = math.floor(self.sel) + 1
    if xs and ys and xs[i] and ys[i] then
      local px, py = self:to_px(xs, ys, i)
      g:set_color(255, 70, 70, 1)
      g:stroke_ellipse(px - 7, py - 7, 14, 14, 2)
      g:fill_ellipse(px - 3, py - 3, 6, 6)
    end
    if self.selname and self.selvals then
      local v = self.selvals
      local s = "#" .. math.floor(self.sel) .. "  " .. self.selname ..
        "   " .. self:name_of(self.xcol) .. " " .. fmt(v[self.xcol]) ..
        "   " .. self:name_of(self.ycol) .. " " .. fmt(v[self.ycol]) ..
        (self.ccol >= 0 and ("   " .. self:name_of(self.ccol) .. " " .. fmt(v[self.ccol])) or "")
      g:set_color(230, 230, 235)
      g:draw_text(s, 8, h - BOTTOM + 4, w - 16, 12)
    end
  end
end
