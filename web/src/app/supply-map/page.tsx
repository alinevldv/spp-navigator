"use client";
import { useState } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { SupplyMapView } from "@/components/SupplyMapView";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function SupplyMapPage() {
  const { datasetId, asOf } = useSettings();
  const [gid, setGid] = useState("G13");
  const m = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/supply-map", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  return (
    <>
      <h1>Supply chain map</h1>
      <GroupPicker value={gid} onChange={setGid} />
      {m.data ? <SupplyMapView map={m.data} /> : <Loading error={m.error} loading={m.loading} />}
    </>
  );
}
