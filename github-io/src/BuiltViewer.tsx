/**
 * Draws an example that was built when the site was published: its mesh is a
 * file of the site, so nothing runs and nothing is asked of the kernel. A
 * board gets a parts list that hides and shows its parts.
 */
import { Bounds, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import {
  CadbuildrPartsTree,
  MeshGroup,
  type SerializedMeshPayload,
} from "@cadbuildr/sdk-react";
import React from "react";

export function BuiltViewer(props: {
  /** Changes when another example is shown: the camera frames it and every part is shown again. */
  modelKey: string;
  meshPayload: SerializedMeshPayload;
  background: string;
  cameraPosition: [number, number, number];
  fov: number;
  meshPosition: [number, number, number];
  meshRotation: [number, number, number];
  /** Title of the parts list; without one there is no list. */
  treeTitle?: string;
}): React.ReactElement {
  const [hidden, setHidden] = React.useState<ReadonlySet<string>>(new Set());
  React.useEffect(() => setHidden(new Set()), [props.modelKey]);
  const toggle = (nodeId: string): void =>
    setHidden((previous) => {
      const next = new Set(previous);
      if (!next.delete(nodeId)) next.add(nodeId);
      return next;
    });

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <Canvas camera={{ position: props.cameraPosition, fov: props.fov, near: 0.1, far: 50000 }}>
        <color attach="background" args={[props.background]} />
        <ambientLight intensity={0.9} />
        <hemisphereLight intensity={0.35} color="#ffffff" groundColor="#3a4446" />
        <directionalLight intensity={1.0} position={[300, 500, 400]} />
        <Bounds key={props.modelKey} fit margin={1.3}>
          <MeshGroup
            meshPayload={props.meshPayload}
            position={props.meshPosition}
            rotation={props.meshRotation}
            hidden={hidden}
          />
        </Bounds>
        <OrbitControls makeDefault />
      </Canvas>
      {props.treeTitle ? (
        <CadbuildrPartsTree
          partInstances={props.meshPayload.partInstances}
          hidden={hidden}
          onToggle={toggle}
          title={props.treeTitle}
          style={{ position: "absolute", top: 12, right: 12, maxHeight: "calc(100% - 24px)", overflow: "auto" }}
        />
      ) : null}
    </div>
  );
}
