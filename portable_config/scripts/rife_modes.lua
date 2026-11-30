-- Export the active video's color description for the VapourSynth script
-- and manage F1/F2/F3 RIFE profile switching without metadata race conditions.

local mp = require 'mp'
local utils = require 'mp.utils'

local params_path = mp.command_native({"expand-path", "~~/vs/mpv_video_params.json"})

local function write_params(params)
    if type(params) ~= "table" then
        return false, "no video-params"
    end

    local payload = {
        colormatrix = params.colormatrix,
        gamma = params.gamma,
        primaries = params.primaries,
        colorlevels = params.colorlevels,
    }

    if not payload.colormatrix or not payload.gamma or not payload.primaries then
        return false, "missing color fields"
    end

    local tmp_path = params_path .. ".tmp"
    local f, err = io.open(tmp_path, "wb")
    if not f then
        mp.msg.error("RIFE: cannot write color metadata: " .. tostring(err))
        return false, "write failed"
    end

    f:write(utils.format_json(payload))
    f:close()

    os.remove(params_path)
    local ok, rename_err = os.rename(tmp_path, params_path)
    if not ok then
        mp.msg.error("RIFE: cannot publish color metadata: " .. tostring(rename_err))
        return false, "rename failed"
    end

    mp.msg.info(string.format(
        "RIFE metadata: matrix=%s transfer=%s primaries=%s range=%s",
        tostring(payload.colormatrix), tostring(payload.gamma),
        tostring(payload.primaries), tostring(payload.colorlevels)
    ))
    return true, payload
end

local function clear_params()
    os.remove(params_path)
    os.remove(params_path .. ".tmp")
end

local function save_params(_, params)
    local ok, res = write_params(params)
    if not ok and res == "missing color fields" then
        mp.msg.warn("RIFE: video-params missing color fields; metadata file not updated")
    end
end

local function restore_profiles()
    mp.commandv("apply-profile", "VapourSynthDisplay", "restore")
    mp.commandv("apply-profile", "VapourSynth", "restore")
end

local function set_mode(mode)
    if mode == "off" then
        restore_profiles()
        mp.osd_message("RIFE: disabled")
        return
    end

    local params = mp.get_property_native("video-params")
    local ok, res = write_params(params)
    if not ok then
        mp.osd_message("RIFE: waiting for video parameters")
        return
    end

    if tostring(res.colormatrix or ""):lower() == "dolbyvision" then
        restore_profiles()
        mp.msg.warn("RIFE: Dolby Vision is not supported")
        mp.osd_message("RIFE: Dolby Vision is not supported", 3)
        return
    end

    restore_profiles()
    if mode == "60" then
        mp.commandv("apply-profile", "VapourSynth")
        mp.osd_message("RIFE: target 60 FPS")
    elseif mode == "display" then
        mp.commandv("apply-profile", "VapourSynthDisplay")
        mp.osd_message("RIFE: display refresh")
    else
        mp.msg.warn("RIFE: unknown mode " .. tostring(mode))
    end
end

mp.register_script_message("set-mode", set_mode)
mp.register_event("start-file", clear_params)
mp.register_event("end-file", clear_params)
mp.observe_property("video-params", "native", save_params)
mp.register_event("file-loaded", function()
    save_params("video-params", mp.get_property_native("video-params"))
end)
