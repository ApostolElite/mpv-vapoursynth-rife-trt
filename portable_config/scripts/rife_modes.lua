-- Export the active video's color description for the VapourSynth script.
-- mpv loads this automatically from portable_config/scripts/.

local mp = require 'mp'
local utils = require 'mp.utils'

local params_path = mp.command_native({"expand-path", "~~/vs/mpv_video_params.json"})

local function save_params(_, params)
    if type(params) ~= "table" then
        return
    end

    local payload = {
        colormatrix = params.colormatrix,
        gamma = params.gamma,
        primaries = params.primaries,
        colorlevels = params.colorlevels,
    }

    if not payload.colormatrix or not payload.gamma or not payload.primaries then
        mp.msg.warn("RIFE: video-params missing color fields; metadata file not updated")
        return
    end

    local tmp_path = params_path .. ".tmp"
    local f, err = io.open(tmp_path, "wb")
    if not f then
        mp.msg.error("RIFE: cannot write color metadata: " .. tostring(err))
        return
    end

    f:write(utils.format_json(payload))
    f:close()

    os.remove(params_path)
    local ok, rename_err = os.rename(tmp_path, params_path)
    if not ok then
        mp.msg.error("RIFE: cannot publish color metadata: " .. tostring(rename_err))
        return
    end

    mp.msg.info(string.format(
        "RIFE metadata: matrix=%s transfer=%s primaries=%s range=%s",
        tostring(payload.colormatrix), tostring(payload.gamma),
        tostring(payload.primaries), tostring(payload.colorlevels)
    ))
end

mp.observe_property("video-params", "native", save_params)
mp.register_event("file-loaded", function()
    mp.add_timeout(0.25, function()
        save_params("video-params", mp.get_property_native("video-params"))
    end)
end)
