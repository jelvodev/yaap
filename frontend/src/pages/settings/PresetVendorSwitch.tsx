import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import type { components } from "../../api/schema";
import { Segmented } from "../../components/workbench/Workbench";

type VendorState = components["schemas"]["PresetVendorOut"];

/** The stored choice that lets the presets follow what is connected. */
const AUTOMATIC = "auto";

/** The hint under the switch when no switch has just happened. */
function vendorHint(state: VendorState): string {
  const using = state.vendors.find((vendor) => vendor.name === state.current)?.label;
  if (state.choice === AUTOMATIC) {
    const now = using ? `The presets use ${using} now.` : "The presets mix vendors, so they stay as they are.";
    // The backend picks the first connected vendor in this order.
    const [first, ...others] = state.vendors.map((vendor) => vendor.label);
    return `Follows what is connected: ${first} when it is connected, else ${others.join(" or ")}. ${now}`;
  }
  return using
    ? "Switching moves every preset and the utility model to the other vendor's model of the same size."
    : "The presets mix vendors; choose one to move them all.";
}

/** Which vendor the environment's presets use, and the switch that moves them all to another one. */
function usePresetVendor(environmentId: number, onSwitched: () => Promise<void>) {
  const [state, setState] = useState<VendorState | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  const reload = useCallback(async () => {
    const { data } = await api.GET("/api/v1/environments/{environment_id}/presets/vendor", {
      params: { path: { environment_id: environmentId } },
    });
    setState(data ?? null);
  }, [environmentId]);

  useEffect(() => {
    setMessage(null);
    void reload();
  }, [reload]);

  const choose = useCallback(
    async (vendor: string) => {
      setBusy(true);
      const { data, error } = await api.PUT("/api/v1/environments/{environment_id}/presets/vendor", {
        params: { path: { environment_id: environmentId } },
        body: { vendor },
      });
      setBusy(false);
      setFailed(Boolean(error));
      if (error || !data) {
        setMessage(errorMessage(error));
        return;
      }
      setState(data);
      const vendorLabel = data.vendors.find((item) => item.name === vendor)?.label ?? vendor;
      const label = vendor === AUTOMATIC ? "the connected vendor" : vendorLabel;
      setMessage(
        data.changed === 0
          ? vendor === AUTOMATIC
            ? "The presets follow what is connected."
            : `The presets already use ${label}.`
          : `${data.changed} ${data.changed === 1 ? "model" : "models"} moved to ${label}.`,
      );
      await onSwitched();
    },
    [environmentId, onSwitched],
  );

  return { state, busy, message, failed, choose };
}

export default function PresetVendorSwitch({
  environmentId,
  onSwitched,
}: {
  environmentId: number;
  onSwitched: () => Promise<void>;
}) {
  const { state, busy, message, failed, choose } = usePresetVendor(environmentId, onSwitched);
  if (!state || state.vendors.length < 2) return null;
  return (
    <div className="settings-vendor">
      <span className="settings-vendor-label" id="preset-vendor-label">
        Default vendor
      </span>
      <fieldset className="settings-vendor-choice" disabled={busy} aria-labelledby="preset-vendor-label">
        <Segmented
          label="Default vendor of the presets"
          value={state.choice}
          onChange={(vendor) => {
            if (vendor !== state.choice) void choose(vendor);
          }}
          options={[
            { value: AUTOMATIC, label: <span title="Follows what is connected">Automatic</span> },
            ...state.vendors.map((vendor) => ({
              value: vendor.name,
              label: <span title={vendor.models.join(", ")}>{vendor.label}</span>,
            })),
          ]}
        />
      </fieldset>
      <span className={failed ? "form-error" : "settings-vendor-hint"} role="status">
        {message ?? vendorHint(state)}
      </span>
    </div>
  );
}
