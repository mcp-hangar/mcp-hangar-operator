# Changelog

## [0.17.43](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.42...v0.17.43) (2026-12-29)

### Security

- **deps:** the operator image is built with Go 1.27.5 and `golang.org/x/net` 0.64.0, which fix CVE-2026-97044, CVE-2026-97048, CVE-2026-97049, CVE-2026-97050 and CVE-2026-97053 (all HIGH). The v0.17.42 image, built with Go 1.27.4 and `golang.org/x/net` 0.62.0, carries them. ([#441](https://github.com/mcp-hangar/mcp-hangar-operator/pull/441))

## [0.17.42](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.41...v0.17.42) (2026-12-07)

### Security

- **deps:** bump `go.opentelemetry.io/otel/sdk` and `go.opentelemetry.io/otel/trace` from v1.45.0 to v1.47.0 to resolve GO-2026-6974 (AttributeValueLengthLimit bypass via U+FFFD runes). ([#429](https://github.com/mcp-hangar/mcp-hangar-operator/pull/429))

## [0.17.41](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.40...v0.17.41) (2026-11-21)

### Security

- **deps:** the operator image is built with Go 1.27.4, which fixes CVE-2026-97054 in `net/http` (HIGH). The image built with 1.27.3, up to v0.17.40, carried it in its standard library. ([#420](https://github.com/mcp-hangar/mcp-hangar-operator/pull/420))

## [0.17.40](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.39...v0.17.40) (2026-11-19)

### Fixed

- **controller:** an MCPServer's conditions now agree with its `State` in the
  three places that still disagreed. A remote server that recovers clears the
  `Degraded=True` its failing branch wrote, so an alert on it stops firing. A
  container server that leaves Ready (containers starting, a tools read that
  fails, a pod pending, recreated or stuck) reports `Available=False` and no
  ready or available replicas, where it kept those of its last Ready. A server
  held because core is incompatible reads `State=Initializing` beside its
  `Ready=False`, not the `State` it had before ([#413](https://github.com/mcp-hangar/mcp-hangar-operator/pull/413))

## [0.17.39](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.38...v0.17.39) (2026-11-12)

### Fixed

- **controller:** an `MCPEgressPolicy` on an `MCPServerGroup` with both
  `mode: container` and `mode: remote` members no longer reports
  `backstopEnforcement: Enforcing` for the whole group. The backstop selects the
  pods of the container members only; a remote member's traffic leaves from the
  gateway pod, so only the L7 rules in core apply to it. Such a policy now keeps
  its backstop, reports `BackstopApplied=True` with reason
  `RemoteMembersNotCovered` and a message naming the remote members, and reads
  `backstopEnforcement: Partial` where it used to read `Enforcing`. `Unenforced`
  and `Unverified` are reported as before, and `Degraded` is not set. Groups of
  only container members, and groups of only remote members (`NotApplicable`),
  report as before ([#412](https://github.com/mcp-hangar/mcp-hangar-operator/pull/412))
- **controller:** an MCPServer that leaves the Ready state now reports
  `Ready=False` under the reason of what went wrong. A remote server that core
  reports failing, cannot be asked about, or refuses the operator's credentials
  for, a container server whose pod is pending, starting, gone or whose tool
  list cannot be read, and a server whose registration with core does not
  complete, used to keep an earlier `Ready=True`, so the `Ready` column and
  `kubectl wait --for=condition=Ready` reported it as serving ([#411](https://github.com/mcp-hangar/mcp-hangar-operator/pull/411))

## [0.17.38](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.37...v0.17.38) (2026-11-12)

### Fixed

- **controller:** deliver an L7 policy to each Ready gateway pod and read it
  back there before reporting `L7Delivered=True`. The operator used to push
  through `--hangar-url` and take a 2xx as delivered. During a rolling update of
  a single-replica gateway with no durable backend (the mcp-hangar chart
  default) the Service could route that push to the old pod, which was about to
  be deleted. The new pod then served with no L7 policy until the informer
  resync, up to about 11 hours, while the status still said delivered. When
  `--hangar-url` is a cluster Service name (`<service>.<namespace>.svc...`), the
  operator now dials each Ready, non-terminating pod in that namespace that
  `--hangar-gateway-selector` matches. It uses the pod IP and the container port
  named `http`, keeps the Service host for the Host header and TLS
  verification, and reads the policy back with
  `GET /api/mcp_servers/<id>/l7_policy`. Until every such pod holds the policy,
  `L7Delivered` is False with a message naming the pods, the policy is
  Degraded, and the push is retried every 10 seconds. Gateway-labelled pods in
  other namespaces are never sent the API key. The operator's core API key now
  needs `policy:read` as well as `policy:write`; the built-in
  `kubernetes-operator` and `provider-admin` roles hold both. With any other
  `--hangar-url`, or no Ready gateway pod in the namespace, the push goes
  through `--hangar-url` as before ([#406](https://github.com/mcp-hangar/mcp-hangar-operator/pull/406))

## [0.17.37](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.36...v0.17.37) (2026-11-09)

### Added

- **controller:** the operator reads core's version from `GET /api/system/` on start, on every reconnect and once a minute, and refuses a core older than 2.27.0, the first with `ssrf.trusted_networks`, which every registration it makes needs. Against such a core it registers no `MCPServer`, starts no pod for a new container-mode one and delivers no L7 policy. It reports the refusal once for the whole operator: a Warning Event `CoreIncompatible` regarding the operator's Pod, an error log line and the new `mcp_operator_core_compatibility{state}` gauge. An `MCPServer` reports `Ready=False` with reason `CoreIncompatible` and an `MCPEgressPolicy` reports `L7Delivered=False` with that reason; neither goes `Degraded`. A version the operator cannot read, for example because its API key lacks `mcp_servers:read`, holds it the same way with reason `CoreVersionUnknown`. NetworkPolicies and backstops are applied as before. The `hangar_client_*` metrics label the version read `system_info`, which was `capabilities` ([#330](https://github.com/mcp-hangar/mcp-hangar-operator/pull/330))

### Removed

- **api:** remove the v1alpha2 spec fields no controller read: `MCPServer` `spec.startupTimeout`, `spec.healthPath`, `spec.capabilities.enforcementMode`, `spec.capabilities.tools.expectedTools` and `spec.capabilities.tools.schemaDriftAlert` (also under `MCPDiscoverySource` `spec.providerTemplate.spec`), `MCPServerGroup` `spec.healthPolicy.unhealthyThreshold`, `MCPDiscoverySource` `spec.ownership.blockDeletion`, and `MCPEgressPolicy` `spec.upstreams[].match.toolSchemaDigestRef`, `.imageDigest` and `.issuers`. None of them ever changed what the operator did. The violation type enum keeps only the two types the operator emits, `capability_drift` and `undeclared_tool`, and every violation record's `action` is `alert`. `kubectl apply` now rejects a manifest that sets a removed field; see UPGRADE.md ([#401](https://github.com/mcp-hangar/mcp-hangar-operator/pull/401))

### Fixed

- **controller:** whether a NetworkPolicy is enforced is now decided by the operator's own reachability probe instead of the CNI's name. Two canary pods of the operator image run in its namespace behind a NetworkPolicy, and the backstop reads `Enforcing` only when the probe sees that policy block a connection while its control goes through.
  kindnet and any other enforcing CNI the operator does not know now read `Enforcing`; a recognized CNI that does not block reads `Unenforced`; a probe that cannot run reads `Unverified`. The MCPServer `NetworkPolicyApplied` condition and the enforce-egress namespace warning follow the same verdict ([#393](https://github.com/mcp-hangar/mcp-hangar-operator/pull/393))

### Security

- Bump `golang.org/x/net` to v0.62.0 for CVE-2026-78661 (#396). ([#396](https://github.com/mcp-hangar/mcp-hangar-operator/pull/396))

## [0.17.36](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.35...v0.17.36) (2026-11-05)

### Changed

- **controller:** the operator registers every container-mode MCPServer in core
  at `http://<pod IP>:8080/mcp`, under the same Lease claim as a remote one, and
  its pods no longer carry the discovery annotations. The endpoint follows the
  pod and the server is removed from core while the pod has no address; deleting
  the CR removes the server only when the CR holds the claim. A server core
  discovered from the CR's own pod is moved under the claim rather than
  duplicated. `spec.healthPath` is no longer used ([#334](https://github.com/mcp-hangar/mcp-hangar-operator/pull/334))

## [0.17.35](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.34...v0.17.35) (2026-10-22)

### Fixed

- **controller:** a key-pinned container-mode MCPServer that core refuses to
  register, or that core does not carry a key list for, now keeps that reason in
  status after its pod runs. The tools read that followed used to replace it with
  `ToolsFetchFailed: provider not found`, or report Ready when core held a server
  of that name registered by someone else ([#383](https://github.com/mcp-hangar/mcp-hangar-operator/pull/383))

## [0.17.34](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.33...v0.17.34) (2026-10-21)

### Added

- **controller:** `manager render < mcpserver.yaml` prints the Deployment the operator would apply for a container-mode MCPServer (ADR-031). For a `kbs-attested` server, that output is the input Kata's `genpolicy` needs. Run it from the operator image of the release you deploy, against the stored object (`kubectl get mcpserver NAME -o yaml`), whose generation the pod template carries. A golden-file test pins the rendering of a `kbs-attested` server. Any change to it comes with an upgrade note. ([#377](https://github.com/mcp-hangar/mcp-hangar-operator/pull/377))
- **controller:** the operator writes `spec.initData` byte for byte into the pod's `io.katacontainers.config.hypervisor.cc_init_data` annotation (gzip-compressed, then base64-encoded, as Kata reads it). It publishes the SHA-256, SHA-384 and SHA-512 of those bytes as `status.initDataDigests` (ADR-031). It now registers a key-pinned server that declares `issuance: kbs-attested` with a core that advertises `declared_key_issuance`, carrying the declaration in the key list. An older core still gets no such server. ([#376](https://github.com/mcp-hangar/mcp-hangar-operator/pull/376))
- **api:** `MCPServerSpec` gains `initData`, the init-data document a confidential guest is launched with (ADR-031). On a container-mode server whose `spec.tls.peerIdentity.issuance` is `kbs-attested`, the CRD now requires `initData` naming `spec.tls.peerIdentity.keyRef`, a digest-pinned `spec.image`, no `env` taken from a Secret, only `emptyDir` volumes and `automountServiceAccountToken: false`. It refuses `initData` on any other server and on a discovery template. The operator does not yet carry the field into the pod. ([#373](https://github.com/mcp-hangar/mcp-hangar-operator/pull/373))
- **config:** a ValidatingAdmissionPolicy, `kbs-attested-image`, refuses the `hangar.io/allow-mutable-image` annotation on any MCPServer whose `spec.tls.peerIdentity.issuance` is `kbs-attested` (ADR-030 §4). It has no parameters and a `Deny` binding, so it holds whatever `imageDigestPolicy` says and with the params ConfigMap missing. A key-pinned server without the declaration keeps the opt-out. ([#369](https://github.com/mcp-hangar/mcp-hangar-operator/pull/369))

### Security

- **deps:** the operator image is built with Go 1.27.3, which fixes CVE-2026-111943 in `crypto/x509` (HIGH). The image built with 1.27.2 carried it in its standard library. ([#375](https://github.com/mcp-hangar/mcp-hangar-operator/pull/375))

## [0.17.33](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.32...v0.17.33) (2026-10-21)

### Changed

- **controller:** moving a server core discovered from an `MCPServer`'s own pod to a key-pinned registration now also needs core to report the server's provenance as `discovery` (core 2.32.0 or newer). A server under the same name that core says a human registered is reported as `NameTaken` and left alone, even while the CR's Deployment still stamps its pods for discovery. A core that reports no provenance is judged by the Deployment alone, as before. ([#367](https://github.com/mcp-hangar/mcp-hangar-operator/pull/367))

## [0.17.32](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.31...v0.17.32) (2026-10-20)

### Added

- **controller:** a remote `MCPServer` with `spec.tls.peerIdentity` is registered with core together with its key list (ADR-030 §4). The operator registers it only when core lists the `peer_identity` capability in `GET /api/system` and `hangar.url` is `https`. A declared `issuance` is not registered either, because core does not record it yet. In each of these cases the CR reports `Degraded` with reason `PeerIdentityNotCarried`. A changed endpoint or key list is delivered to core in place with `PUT`, keeping the server's identity, rather than by removing the server and registering it again. A refused delivery is retried. A container-mode `MCPServer` with a peer identity is still held without a pod. ([#361](https://github.com/mcp-hangar/mcp-hangar-operator/pull/361))
- **controller:** a container-mode `MCPServer` with `spec.tls.peerIdentity` now runs (ADR-030 §4a, §4c, §4f).
  - **Registration:** it is registered with core with its key list before its pod exists, without an endpoint, and core is not asked to start it until it has one.
  - **Endpoint:** it follows the pod. It is set to `https://<pod IP>:8080` (IPv6 bracketed) once the pod has an address, and cleared while no pod has one, so a call is refused rather than sent to an address another pod may inherit.
  - **Discovery:** its pod carries no discovery annotations, so core never discovers it as a plain server.
  - **Moving a discovered server:** a server that core discovered from this MCPServer's own pod before the key was declared is updated in place, not registered again. A server under the same name that someone else registered is reported as `NameTaken` and left alone.
  - **Refused registrations:** when a key-pinned CR cannot be registered (no capability, plaintext `hangar.url`, or a declared `issuance`), anything it registered before is removed from core rather than left serving the name plain. ([#363](https://github.com/mcp-hangar/mcp-hangar-operator/pull/363))
- **api:** a container-mode `MCPServer` whose `spec.tls.peerIdentity.issuance` is `kbs-attested` must set `spec.runtimeClassName` (ADR-030 §4, T14). An attested key is released only to a guest in a confidential runtime. This is a precondition, not evidence: any runtime class satisfies it, and none attests anything by itself. A remote server, or a container whose keys the operator manages, needs no runtime class. ([#366](https://github.com/mcp-hangar/mcp-hangar-operator/pull/366))
- **api:** `MCPServerSpec` gains an optional `runtimeClassName`, passed into the provider pod's `RuntimeClassName`, so a server can run under a sandboxed runtime such as gVisor or Kata, or in a confidential VM. The name must be a DNS subdomain. The class must exist in the cluster; the kubelet refuses a pod naming one that does not. Absent, the pod uses the cluster's default runtime as before. ([#364](https://github.com/mcp-hangar/mcp-hangar-operator/pull/364))

## [0.17.31](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.30...v0.17.31) (2026-10-20)

### Added

- **api:** `MCPServerSpec` gains `tls: {peerIdentity: {keyRef, spkiSha256, issuance}, maxConnectionAge}` (ADR-030), validated by the apiserver with no webhook. `spkiSha256` takes one to sixteen key pins, each in the canonical `sha256:` plus 64-lowercase-hex form. `keyRef` is required. `issuance` accepts only `kbs-attested`. `maxConnectionAge` must be positive and needs a `peerIdentity`. A remote key-pinned server needs an `https` endpoint. An `MCPDiscoverySource` whose `providerTemplate` carries a `peerIdentity` is refused, since every server it yields would share one key list. This operator does not yet register a key-pinned server with its key list, so a CR that declares `peerIdentity` is neither run nor registered. It reports `Ready=False` with reason `PeerIdentityNotCarried`, instead of being served as a plain server. ([#359](https://github.com/mcp-hangar/mcp-hangar-operator/pull/359))

## [0.17.30](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.29...v0.17.30) (2026-10-15)

### Added

- Optional provider ingress isolation allows TCP/8080 only from the configured gateway namespace and pod selector. ProviderIngressApplied reports observed enforcement separately from egress; per-MCPServer opt-in/opt-out and owned-policy cleanup are supported. ([#348](https://github.com/mcp-hangar/mcp-hangar-operator/pull/348))

### Fixed

- MCPEgressPolicy Audit mode no longer installs a blocking network backstop and removes either existing flavor when returning from Enforce. DefaultAction Allow omits the policy-owned backstop without widening independent NetworkPolicies; core continues evaluating L7 rules. ([#343](https://github.com/mcp-hangar/mcp-hangar-operator/pull/343))

### Security

- Bump `google.golang.org/grpc` to v1.83.2, which fixes CVE-2026-84445 (denial of service through malformed RPC requests) that Trivy reports on the 0.17.29 image. v1.83.1 fixed the other gRPC finding but not this one. ([#347](https://github.com/mcp-hangar/mcp-hangar-operator/pull/347))
- Bump `golang.org/x/net` (v0.60.0), `google.golang.org/grpc` (v1.83.1) and the OpenTelemetry trace exporters and SDK (v1.45.0) past the vulnerabilities `govulncheck` reports as reachable from the operator (GO-2026-6617, -6612, -6611, -6610, -6603, -6505 and -6348). The operator links these only as indirect dependencies of controller-runtime. ([#345](https://github.com/mcp-hangar/mcp-hangar-operator/pull/345))

## [0.17.29](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.28...v0.17.29) (2026-10-14)

### Fixed

- An `MCPDiscoverySource` of `type: Namespace` without `spec.providerTemplate.spec.endpoint` is now refused at admission, with a message naming the field. It used to yield `mode: remote` MCPServers with no endpoint, which the MCPServer CEL rules refused on every scan (#329). The sample and the README show the field. ([#341](https://github.com/mcp-hangar/mcp-hangar-operator/pull/341))

## [0.17.28](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.27...v0.17.28) (2026-10-14)

### Fixed

- **controller:** an MCPEgressPolicy whose target is a `mode: remote` MCPServer, or a
  group of only remote servers, no longer reports `BackstopApplied=True` and
  `backstopEnforcement: Enforcing`. A remote server has no pods, so the
  NetworkPolicy built from its selector selected nothing. No backstop is written (and
  one left behind is removed); the policy reports `BackstopApplied=False` with
  reason `RemoteTargetHasNoPods` and `backstopEnforcement: NotApplicable`, and the L7
  rules are still delivered to core ([#338](https://github.com/mcp-hangar/mcp-hangar-operator/pull/338))

## [0.17.27](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.26...v0.17.27) (2026-10-13)

### Added

- **api:** `spec.healthPath` on MCPServer, the path core's discovery probes on a
  container-mode server's pod, stamped as `mcp-hangar.io/health-path`. Unset,
  core's default `/health` applies; since core 2.27.1 a 404 there falls back to an
  MCP `initialize` on `/mcp`, so a server without a health endpoint is no longer
  quarantined. The remote e2e now runs core's discovery with its health check on ([#322](https://github.com/mcp-hangar/mcp-hangar-operator/pull/322))

## [0.17.26](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.25...v0.17.26) (2026-10-13)

### Added

- **controller:** register a `mode: remote` MCPServer with core when core does
  not hold a server by that name, start it once before reporting Ready, and
  deregister it when the CR is deleted. Which MCPServer registered a name is a
  Lease `mcp-server-<name>` in the operator's namespace, claimed before core is
  asked; a CR in another namespace with the same name is Degraded/`NameTaken`. A
  CR naming a server core already holds stays a mirror. A changed endpoint
  re-registers the server. New Degraded reasons: `EndpointNotTrusted` (names
  core's `ssrf.trusted_networks`), `RegistrationForbidden`, `StartFailed`,
  `RegistrationFailed` ([#320](https://github.com/mcp-hangar/mcp-hangar-operator/pull/320))

## [0.17.25](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.24...v0.17.25) (2026-10-13)

### Removed

- **cmd:** remove the `--webhook-annotation-rules` and `--image-digest-policy`
  flags, ignored since 0.17.24; the operator now exits on either as an unknown
  flag ([#318](https://github.com/mcp-hangar/mcp-hangar-operator/pull/318))

## [0.17.24](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.23...v0.17.24) (2026-10-13)

### Removed

- **webhook:** remove the MCPServer webhook's copies of the wildcard egress
  opt-in and the image digest policy; the ValidatingAdmissionPolicies in
  `config/admissionpolicy/` are the only enforcement. `--webhook-annotation-rules`
  and `--image-digest-policy` are accepted and ignored, with a log line when set,
  and go in a later release ([#315](https://github.com/mcp-hangar/mcp-hangar-operator/pull/315))

## [0.17.23](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.22...v0.17.23) (2026-10-12)

### Fixed

- **webhook:** the wildcard-egress admission policy re-judges an update only when
  the egress rules or the opt-in annotation change, as the 0.17.22 upgrade note
  says. It compared the whole spec, so a server stored before the policy, with
  wildcard egress and no opt-in, was refused any spec change, including the
  endpoint or image the discovery controller rewrites on resync ([#313](https://github.com/mcp-hangar/mcp-hangar-operator/pull/313))

## [0.17.22](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.21...v0.17.22) (2026-10-12)

### Added

- **webhook:** ship the wildcard egress opt-in and the image digest policy as
  ValidatingAdmissionPolicies in `config/admissionpolicy/`, so the apiserver
  enforces them with the operator's webhooks off. The digest level is the
  `imageDigestPolicy` key of a params ConfigMap (`warn`, `block`, `off`). The
  webhook copies stay behind `--webhook-annotation-rules` (default true) for this
  release; `config/default` installs the policies and sets it false ([#310](https://github.com/mcp-hangar/mcp-hangar-operator/pull/310))

## [0.17.21](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.20...v0.17.21) (2026-10-12)

### Changed

- **controller:** container-mode MCPServers now run as a Deployment named `mcp-provider-<name>`. The operator no longer creates a fixed-name Pod. `spec.replicas` stays 0 or 1, and the strategy is `Recreate`, so two pods never serve one name to core.
  - Kubelet restarts a crashed server with its own CrashLoopBackOff, in place of the operator's delete-and-recreate backoff. A crash loop or an image pull failure is reported as `Dead` with the container's waiting reason, and `status.consecutiveFailures` follows the restart count (capped at 5).
  - A pod created by an earlier operator is deleted when the Deployment takes over.
  - The operator needs `apps/deployments` write and no longer writes pods. ([#308](https://github.com/mcp-hangar/mcp-hangar-operator/pull/308))

## [0.17.20](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.19...v0.17.20) (2026-10-12)

### Changed

- **controller:** the NetworkPolicies and CiliumNetworkPolicies the operator owns are written with Server-Side Apply under the field manager `mcp-hangar-operator`. Before, they were written with a full Update. A label or annotation that another actor adds to the per-server policy or to an MCPEgressPolicy backstop now survives a reconcile; the old Update replaced them. Pods are still written as before. ([#302](https://github.com/mcp-hangar/mcp-hangar-operator/pull/302))

### Fixed

- **controller:** deleting a `mode: remote` MCPServer no longer deletes the server of the same name in core. Such a CR only mirrors a server declared elsewhere, usually core's config, and deleting it took that server out of core until the next reload. The operator now deregisters a remote server only when the CR carries `mcp-hangar.io/registered-by: operator`, and emits a `DeregistrationSkipped` Event otherwise. Container-mode servers are deregistered as before. ([#299](https://github.com/mcp-hangar/mcp-hangar-operator/pull/299))
- **controller:** an MCPEgressPolicy with FQDN upstreams on Cilium now reports `Degraded` with reason `FQDNLookupsUnobserved` when NodeLocal DNSCache keeps Cilium's DNS proxy from seeing the lookups. The status used to say "FQDN + CIDR enforced" while every hostname upstream was denied. There are two such cases, and the message names the cache, the denied upstreams and the fix for each:

  - The cache runs on the host network. Run it as a pod behind a CiliumLocalRedirectPolicy instead.
  - The cache runs as a pod, but `--dns-egress-selectors` does not select its pods. Add `--dns-egress-selectors=kube-system/k8s-app=node-local-dns`. ([#300](https://github.com/mcp-hangar/mcp-hangar-operator/pull/300))

### Security

- **controller:** the Cilium-flavor MCPEgressPolicy backstop now denies port 53 to `world`. Before, a governed pod got answers from a DNS resolver on the internet even though the DNS allow rule names only the cluster resolver. That channel bypassed the egress allow-list, for example for DNS tunnelling. The Vanilla flavor was not affected. A policy with a CIDR upstream on port 53 outside the cluster is now denied on that port. ([#305](https://github.com/mcp-hangar/mcp-hangar-operator/pull/305))

## [0.17.19](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.18...v0.17.19) (2026-10-11)

### Changed

- **controller:** the MCPServer, MCPDiscoverySource and MCPEgressPolicy
  controllers write status as a merge patch against what they read, with an
  optimistic lock, and skip the write when a reconcile computed the status it
  already had; a steady policy no longer rewrites its status every pass ([#295](https://github.com/mcp-hangar/mcp-hangar-operator/pull/295))

## [0.17.18](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.17...v0.17.18) (2026-10-11)

### Added

- **api:** `kubectl get --field-selector` works on MCPServer `spec.mode` and
  `status.state`, and on MCPEgressPolicy `spec.mode` and `spec.targetRef.kind`
  (Kubernetes 1.31 or later) ([#287](https://github.com/mcp-hangar/mcp-hangar-operator/pull/287))
- **infra:** the operator logs its version and commit at startup, stamped into
  the binary by the image build, which is now `-trimpath` with stripped symbols
  and digest-pinned base images ([#281](https://github.com/mcp-hangar/mcp-hangar-operator/pull/281))

### Changed

- **controller:** an MCPServerGroup counts starting members, and members with no
  state yet, in the new `status.initializingCount` instead of `coldCount`, and
  its member list no longer carries `lastHealthCheck`, so a member's health
  probe no longer rewrites the group status ([#289](https://github.com/mcp-hangar/mcp-hangar-operator/pull/289))
- **controller:** an MCPServerGroup no longer takes a finalizer, so deleting one
  no longer waits for a running operator; its metrics are cleared when the
  operator sees it gone, and the finalizer is removed from existing groups ([#290](https://github.com/mcp-hangar/mcp-hangar-operator/pull/290))
- **controller:** the MCPEgressPolicy controller reuses its CiliumNetworkPolicy
  CRD lookup for five minutes instead of repeating it on every reconcile, which
  on a cluster without Cilium was a discovery request each time ([#291](https://github.com/mcp-hangar/mcp-hangar-operator/pull/291))

### Removed

- **api:** `MCPServer.status.phase` is gone. Nothing ever wrote it; `status.state`
  and the conditions carry the server's state ([#284](https://github.com/mcp-hangar/mcp-hangar-operator/pull/284))
- **webhook:** the MCPServerGroup validating webhook is gone. Its one rule,
  `spec.selector` must be set, is the CRD schema's `required`, so a group without
  a selector is still rejected, now without a `failurePolicy: Fail` webhook hop ([#286](https://github.com/mcp-hangar/mcp-hangar-operator/pull/286))

### Fixed

- **controller:** a cold MCPServer's `Ready` condition no longer says it "will
  start on demand"; nothing scales `spec.replicas` up from 0, and the message now
  says to set it to 1. The `startupTimeout` field doc says the operator does not
  act on it ([#285](https://github.com/mcp-hangar/mcp-hangar-operator/pull/285))

## [0.17.17](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.16...v0.17.17) (2026-10-10)

### Changed

- **webhook:** the admission warning for a host-only egress rule now says to
  add a `cidr` or allow the hostname with an MCPEgressPolicy using the Cilium
  flavor, instead of pointing at a Tetragon backend that does not exist ([#275](https://github.com/mcp-hangar/mcp-hangar-operator/pull/275))

### Fixed

- **controller:** a capability violation that persists is recorded once. A
  NetworkPolicy that stays unapplied or a tool count that stays over its limit
  used to add a `status.violations` entry, increment
  `mcp_operator_capability_violations_total` and emit a Warning on every
  reconcile. A violation is recorded when it starts and again only if it clears
  and returns; `ViolationDetected` lists the active types. See UPGRADE.md ([#280](https://github.com/mcp-hangar/mcp-hangar-operator/pull/280))
- **api:** `MCPDiscoverySource.spec.refreshInterval` must be a non-negative
  duration. The schema accepted any string, and a value such as `banana` was
  stored and then broke the operator's decoding of that source ([#278](https://github.com/mcp-hangar/mcp-hangar-operator/pull/278))
- **infra:** the pod-registration webhook reads the MCPServer straight from the
  API server, so a pod applied right after its server is no longer denied
  because the cache had not caught up; with webhooks on, a replica is ready only
  once its webhook server listens; and the kustomize Deployment's
  `terminationGracePeriodSeconds` is 15 s, longer than the 10 s drain, so the
  leader lease release is not cut off ([#276](https://github.com/mcp-hangar/mcp-hangar-operator/pull/276))

## [0.17.16](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.15...v0.17.16) (2026-10-10)

### Fixed

- **controller:** a new MCPServer, discovery source, egress policy or group is
  reconciled in the same pass that adds its finalizer, instead of returning the
  deprecated `Requeue: true`; and on a cluster with Cilium the egress policy's
  CiliumNetworkPolicy backstop is watched, so an edited or deleted one is put
  back without waiting for the next resync ([#273](https://github.com/mcp-hangar/mcp-hangar-operator/pull/273))

## [0.17.15](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.14...v0.17.15) (2026-10-10)

### Changed

- **controller:** Events fire when something changes, not on every poll. An
  unhealthy or unreachable remote MCPServer warned every 10 s, a healthy one
  logged "is ready"/"is healthy" every 5 minutes, and every discovery refresh
  emitted `SyncStarted` and `SyncCompleted`. These now fire on the condition
  transition (and `SyncCompleted` when the sync outcome changes); `SyncStarted`
  is gone ([#271](https://github.com/mcp-hangar/mcp-hangar-operator/pull/271))

## [0.17.14](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.13...v0.17.14) (2026-10-10)

### Fixed

- **controller:** discovery refuses a generated MCPServer name Kubernetes cannot
  use (uppercase, `/`, longer than 63 characters) per entry, with the reason in
  `status.discoveredProviders`, instead of failing at Create; and deleting an
  `Additive` source with `ownership.controller: false` leaves its servers in
  place instead of deleting them. See UPGRADE.md ([#268](https://github.com/mcp-hangar/mcp-hangar-operator/pull/268))

### Security

- **controller:** the operator no longer overwrites or deletes a NetworkPolicy
  that happens to have an MCPServer's per-server policy name but belongs to
  someone else. The server reports `NetworkPolicyApplied=False/PolicyNameTaken`
  with one Warning instead; a policy the operator wrote before it set owner
  references is adopted. See UPGRADE.md ([#269](https://github.com/mcp-hangar/mcp-hangar-operator/pull/269))

## [0.17.13](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.12...v0.17.13) (2026-10-10)

### Security

- **controller:** provider pods keep their restricted security defaults when
  the MCPServer sets only part of `podSecurityContext` or
  `containerSecurityContext` (a partial value used to replace them whole, and
  adding a capability no longer re-grants the dropped ones); an unset
  `spec.resources` gets small requests instead of a BestEffort pod; a
  tag-referenced image is pulled every time; and a deleted server's
  `capability_violations_total` series are removed. See UPGRADE.md ([#266](https://github.com/mcp-hangar/mcp-hangar-operator/pull/266))

## [0.17.12](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.11...v0.17.12) (2026-10-10)

### Fixed

- **controller:** a failing provider pod is restarted with a real backoff (10 s
  doubling to 5 min, then every 10 min once it has failed five times in a row)
  instead of at once and then never; the failure count is capped and reset by a
  spec change; and a pod that exits 0 is restarted with the server
  `Initializing`, not reported `Cold` ([#264](https://github.com/mcp-hangar/mcp-hangar-operator/pull/264))

## [0.17.11](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.10...v0.17.11) (2026-10-10)

### Fixed

- **controller:** a remote MCPServer whose core rejects the operator's
  credentials (401/403) reads `Degraded/CoreAuthRejected` with one Warning,
  re-checked at the steady interval, instead of `HealthCheckFailed` every 10 s
  with a Warning each time, indistinguishable from an outage.
  `--hangar-ca-file` and `--hangar-tls-server-name` let the operator reach an
  https core whose certificate a private CA signed ([#262](https://github.com/mcp-hangar/mcp-hangar-operator/pull/262))

### Security

- **webhook:** an egress rule with `cidr: 0.0.0.0/0` or `::/0` now needs the
  `hangar.io/allow-unrestricted-egress: "true"` annotation, and its use is
  audited with `UnrestrictedEgressAllowed`, as `host: "*"` already was. The CIDR
  forms opened every destination with neither; see UPGRADE.md ([#261](https://github.com/mcp-hangar/mcp-hangar-operator/pull/261))

## [0.17.10](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.9...v0.17.10) (2026-10-10)

### Changed

- **api:** `MCPServer.spec.replicas` is an on/off switch (0 or 1), and the
  scale subresource is gone. The CRD accepted up to 10 and served
  `kubectl scale`, but the operator always ran one pod, so `replicas: 3` and
  `kubectl scale --replicas=5` were accepted and ignored. `status.replicas` now
  reports how many pods exist; see UPGRADE.md ([#259](https://github.com/mcp-hangar/mcp-hangar-operator/pull/259))

### Security

- **infra:** `/metrics` is served over HTTPS and requires a bearer token the API
  server authenticates and authorizes for `get` on the `/metrics` non-resource
  URL. Served plain, any pod in the cluster could read server names, states, tool
  counts and reconcile errors. `--metrics-secure=false` restores plain HTTP; see
  UPGRADE.md ([#258](https://github.com/mcp-hangar/mcp-hangar-operator/pull/258))

## [0.17.9](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.8...v0.17.9) (2026-10-10)

### Added

- **controller:** `--dns-egress-selectors` names resolver pods other than
  `kube-system/k8s-app=kube-dns` that DNS may reach, such as
  `openshift-dns/dns.operator.openshift.io/daemonset-dns=default` on OpenShift,
  in the per-server policy, the namespace default-deny and both backstop
  flavors. Clusters whose resolver is not kube-dns lost DNS in governed
  namespaces, and `--dns-egress-cidrs` could not reach a Service ClusterIP ([#255](https://github.com/mcp-hangar/mcp-hangar-operator/pull/255))

### Fixed

- **controller:** the operator's memory no longer grows with every ConfigMap and
  Service in the cluster. Discovery reads them straight from the API server
  instead of through cluster-wide informers, and cached objects (Pods included)
  are kept without their `managedFields` ([#256](https://github.com/mcp-hangar/mcp-hangar-operator/pull/256))

### Security

- **config:** the operator's ClusterRole no longer grants cluster-wide read on
  `secrets` and `serviceaccounts`, which nothing in the operator reads, and the
  leader-election Role no longer grants full CRUD on `configmaps`: the lock is a
  Lease ([#254](https://github.com/mcp-hangar/mcp-hangar-operator/pull/254))

## [0.17.8](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.7...v0.17.8) (2026-10-10)

### Fixed

- **controller:** one slow or unreachable core no longer stalls every MCPServer.
  A core call now gives up after 5 s with its retries included (it used to hold
  a reconcile for about 43 s on a core that accepted connections and never
  answered), and the MCPServer and MCPEgressPolicy controllers run 4 reconciles
  at once (`--max-concurrent-reconciles`), so a container server's pod is created
  while remote servers wait on core ([#250](https://github.com/mcp-hangar/mcp-hangar-operator/pull/250))

## [0.17.7](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.6...v0.17.7) (2026-10-10)

### Fixed

- **controller:** labelling or un-labelling a namespace `mcp-hangar.io/enforce-egress`
  now reconciles its MCPServers at once. An unpinned server's egress used to be
  withheld (or restored) only at that server's next poll, up to ten minutes later ([#247](https://github.com/mcp-hangar/mcp-hangar-operator/pull/247))

### Security

- **controller:** a served CiliumNetworkPolicy CRD alone no longer counts as
  Cilium. The CRDs outlive `cilium uninstall`, and on such a cluster the Auto
  backstop flavor wrote a CiliumNetworkPolicy nobody reads, deleted the
  NetworkPolicy the real CNI enforces, and reported `Enforcing`. Auto now takes
  the Cilium flavor only when a `cilium` agent DaemonSet is also observed, the
  enforcement probe recognizes Cilium by that agent only, and a policy that asks
  for `flavor: Cilium` where no agent runs gets the Vanilla floor with
  `Degraded=True/CiliumAgentNotObserved`; see UPGRADE.md ([#249](https://github.com/mcp-hangar/mcp-hangar-operator/pull/249))

## [0.17.6](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.5...v0.17.6) (2026-10-09)

### Changed

- **api:** the apiserver now enforces the MCPServer, MCPDiscoverySource and
  MCPEgressPolicy rules that used to live only in the validating webhooks, which
  are off by default: a container-mode MCPServer needs an `image`, a remote-mode
  one an absolute `http`/`https` `endpoint` with a host, `startupTimeout` and
  `shutdownGracePeriod` must be non-negative durations, `expectedTools` entries
  must be non-empty and unique, an egress `cidr` must be a well-formed CIDR, and a
  `ConfigMap` discovery source needs a `configMapRef`. `MCPServer.spec.mode` and
  `MCPEgressPolicy.spec.targetRef` are now immutable. The webhook keeps only the
  checks the schema cannot express (annotation opt-ins, the cross-namespace
  ConfigMap reference, filter regexps) and its warnings; see UPGRADE.md ([#240](https://github.com/mcp-hangar/mcp-hangar-operator/pull/240))

### Security

- **controller:** an MCPServer no longer reports `NetworkPolicyApplied=True` for a
  per-server NetworkPolicy that nothing in the cluster enforces. The condition now
  consults the same enforcement probe as the MCPEgressPolicy backstop:
  `True/PolicyApplied` only when an enforcer is observed,
  `False/PolicyWrittenUnenforced` (plus one `NetworkPolicyUnenforced` Warning) when
  none is, and `Unknown/PolicyWrittenUnverified` when the probe cannot tell. An
  enforce-egress namespace gets a `DefaultDenyUnenforced` Warning when its
  default-deny is written where nothing enforces it. Policies are still written in
  every case; see UPGRADE.md ([#239](https://github.com/mcp-hangar/mcp-hangar-operator/pull/239))

## [0.17.5](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.4...v0.17.5) (2026-10-09)


### Fixed

* **controller:** carry image, command and args from ConfigMap discovery entries ([#233](https://github.com/mcp-hangar/mcp-hangar-operator/issues/233)) ([eb6f131](https://github.com/mcp-hangar/mcp-hangar-operator/commit/eb6f1319337d23d1d1cfbc469dbe77dfd8191dc5)), closes [#206](https://github.com/mcp-hangar/mcp-hangar-operator/issues/206)
* **controller:** delete only the operator's own default-deny when a namespace opts out ([#237](https://github.com/mcp-hangar/mcp-hangar-operator/issues/237)) ([12c7693](https://github.com/mcp-hangar/mcp-hangar-operator/commit/12c76936df9883f123a4686bf2f81d3262b9ce64)), closes [#236](https://github.com/mcp-hangar/mcp-hangar-operator/issues/236)
* **controller:** deliver the L7 rules of an MCPEgressPolicy with networkBackstop.generate=false ([#229](https://github.com/mcp-hangar/mcp-hangar-operator/issues/229)) ([c86dc50](https://github.com/mcp-hangar/mcp-hangar-operator/commit/c86dc500f40d822c4292356dc6fb3c8ef6cf68d5))
* **controller:** follow membership changes of a policy's target ([#226](https://github.com/mcp-hangar/mcp-hangar-operator/issues/226)) ([f4f01c1](https://github.com/mcp-hangar/mcp-hangar-operator/commit/f4f01c1e7f1ef05f0feaf2a4c7bb2fee5d854438)), closes [#190](https://github.com/mcp-hangar/mcp-hangar-operator/issues/190)
* **controller:** own and watch the namespace default-deny backstop ([#232](https://github.com/mcp-hangar/mcp-hangar-operator/issues/232)) ([e83dca6](https://github.com/mcp-hangar/mcp-hangar-operator/commit/e83dca638937e92c8af0ec6e85890f24245b3dca)), closes [#204](https://github.com/mcp-hangar/mcp-hangar-operator/issues/204)
* **controller:** provider pods mount a ServiceAccount token by default ([#231](https://github.com/mcp-hangar/mcp-hangar-operator/issues/231)) ([8c6af36](https://github.com/mcp-hangar/mcp-hangar-operator/commit/8c6af36dcb9bbdce9b8415f24cdecb66e1986d43)), closes [#207](https://github.com/mcp-hangar/mcp-hangar-operator/issues/207)
* **controller:** refuse a ConfigMap discovery source that references another namespace ([#235](https://github.com/mcp-hangar/mcp-hangar-operator/issues/235)) ([de0ee99](https://github.com/mcp-hangar/mcp-hangar-operator/commit/de0ee9930ecef17ab2d131c1103598cdacc512b4))
* **controller:** report a failed L7 push on MCPEgressPolicy as L7Delivered=False and Degraded ([#227](https://github.com/mcp-hangar/mcp-hangar-operator/issues/227)) ([b8cf708](https://github.com/mcp-hangar/mcp-hangar-operator/commit/b8cf7089a826a6dcf67e9bbb4fc7b1ba21ac1751))
* **webhook:** gate pod UPDATE so an admitted pod cannot be relabelled into a registered server's egress ([#225](https://github.com/mcp-hangar/mcp-hangar-operator/issues/225)) ([c72bca5](https://github.com/mcp-hangar/mcp-hangar-operator/commit/c72bca51bda15692d95f924deb285e5e60451d81)), closes [#189](https://github.com/mcp-hangar/mcp-hangar-operator/issues/189)

## [0.17.4](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.3...v0.17.4) (2026-09-24)


### Fixed

* **controller:** re-deliver L7 policies when a gateway pod becomes Ready ([#183](https://github.com/mcp-hangar/mcp-hangar-operator/issues/183)) ([804b861](https://github.com/mcp-hangar/mcp-hangar-operator/commit/804b861ac3f6babb59511a6f95ef59fdc9a0cc7f))

## [0.17.3](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.2...v0.17.3) (2026-09-21)


### Fixed

* **controller:** report whether a written backstop has anything to enforce it ([#177](https://github.com/mcp-hangar/mcp-hangar-operator/issues/177)) ([2414d42](https://github.com/mcp-hangar/mcp-hangar-operator/commit/2414d42ef3d6d94817c9f9848281af3baec7d580)), closes [#172](https://github.com/mcp-hangar/mcp-hangar-operator/issues/172)

## [0.17.2](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.1...v0.17.2) (2026-09-17)


### Fixed

* **controller:** give the ready path's Degraded condition a reason ([#175](https://github.com/mcp-hangar/mcp-hangar-operator/issues/175)) ([a483a06](https://github.com/mcp-hangar/mcp-hangar-operator/commit/a483a06b843e6c0e2305eb1f64ba06fd5fcd5c06)), closes [#174](https://github.com/mcp-hangar/mcp-hangar-operator/issues/174)

## [0.17.1](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.17.0...v0.17.1) (2026-08-24)


### Added

* **api:** an egress policy can select on Mcp-Param-* headers ([#161](https://github.com/mcp-hangar/mcp-hangar-operator/issues/161)) ([5010359](https://github.com/mcp-hangar/mcp-hangar-operator/commit/5010359d19d6b5797dad67d64dc27644650ad653)), closes [#160](https://github.com/mcp-hangar/mcp-hangar-operator/issues/160)

## [0.17.0](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.16.0...v0.17.0) (2026-08-20)


### ⚠ BREAKING CHANGES

* **api:** MCPServer spec.resources takes resource.Quantity values in an open requests/limits map; spec.volumes is corev1.Volume and its mount moves to the new spec.volumeMounts; spec.securityContext is replaced by spec.podSecurityContext and spec.containerSecurityContext. See UPGRADE.md.

### Added

* **api:** embed the corev1 pod types on MCPServer instead of a lossy subset ([#153](https://github.com/mcp-hangar/mcp-hangar-operator/issues/153)) ([edcf782](https://github.com/mcp-hangar/mcp-hangar-operator/commit/edcf7827a54e3d0c695db551d9fe94c7605f1f22))
* **controller:** emit Events through events.k8s.io/v1, and turn SA1019 back on ([#150](https://github.com/mcp-hangar/mcp-hangar-operator/issues/150)) ([ca19ef8](https://github.com/mcp-hangar/mcp-hangar-operator/commit/ca19ef815585e87b55a26befadcfc19f41715f67)), closes [#58](https://github.com/mcp-hangar/mcp-hangar-operator/issues/58)
* **webhook:** warn when a CIDR egress rule cannot match in-cluster on Cilium ([#154](https://github.com/mcp-hangar/mcp-hangar-operator/issues/154)) ([63ca2d3](https://github.com/mcp-hangar/mcp-hangar-operator/commit/63ca2d38c075c8c6027c14b09a4344cae188e5d2)), closes [#152](https://github.com/mcp-hangar/mcp-hangar-operator/issues/152)


### Fixed

* **ci:** make lint runs the linter CI runs ([#155](https://github.com/mcp-hangar/mcp-hangar-operator/issues/155)) ([a4b388f](https://github.com/mcp-hangar/mcp-hangar-operator/commit/a4b388faec3fd711d8db90bab9e72e88d03e1738))

## [0.16.0](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.15.3...v0.16.0) (2026-08-17)


### ⚠ BREAKING CHANGES

* **api:** mcp-hangar.io/v1alpha1 manifests are no longer accepted; apply them as mcp-hangar.io/v1alpha2.

### Added

* **api:** stop serving v1alpha1 ([#136](https://github.com/mcp-hangar/mcp-hangar-operator/issues/136)) ([89c3a82](https://github.com/mcp-hangar/mcp-hangar-operator/commit/89c3a82db938cf7c32048ea4ad15c6278798de7e))

### Fixed

* **api:** delete the unserved v1alpha1 API, and port the wildcard-egress guard it was hiding ([#137](https://github.com/mcp-hangar/mcp-hangar-operator/issues/137)) ([f5c2041](https://github.com/mcp-hangar/mcp-hangar-operator/commit/f5c2041)) -- merged ahead of the release cut, so it ships in 0.16.0, not a follow-up


### Fixed

* **api:** delete the unserved v1alpha1 API, and port the wildcard-egress guard it was hiding ([#137](https://github.com/mcp-hangar/mcp-hangar-operator/issues/137)) ([f5c2041](https://github.com/mcp-hangar/mcp-hangar-operator/commit/f5c2041057064d60ab86ce0151fb28e45bc6ca7c))


### Changed

* **ci:** pre-1.0 breaking changes bump minor, and this release is 0.16.0 ([#139](https://github.com/mcp-hangar/mcp-hangar-operator/issues/139)) ([0562641](https://github.com/mcp-hangar/mcp-hangar-operator/commit/0562641faaadc6bff1cf1fa4c92574494b1e7e88))

## [0.15.3](https://github.com/mcp-hangar/mcp-hangar-operator/compare/v0.15.2...v0.15.3) (2026-08-17)


### Fixed

* **api:** remove MCPServer idleTTL, healthCheck, and circuitBreaker ([#127](https://github.com/mcp-hangar/mcp-hangar-operator/issues/127)) ([317983e](https://github.com/mcp-hangar/mcp-hangar-operator/commit/317983e477e11e509af85f7e654b211293ef40f6)), closes [#120](https://github.com/mcp-hangar/mcp-hangar-operator/issues/120)
* **api:** remove MCPServer observability and unused capability declarations ([#130](https://github.com/mcp-hangar/mcp-hangar-operator/issues/130)) ([3b22f06](https://github.com/mcp-hangar/mcp-hangar-operator/commit/3b22f065191d5eaa90de63e26b7277b3e07fff00)), closes [#121](https://github.com/mcp-hangar/mcp-hangar-operator/issues/121)
* **api:** remove MCPServer spec.tools, which nothing enforced ([#126](https://github.com/mcp-hangar/mcp-hangar-operator/issues/126)) ([1600f8b](https://github.com/mcp-hangar/mcp-hangar-operator/commit/1600f8b4fe312279ac06b2677355f928ac4a35df)), closes [#119](https://github.com/mcp-hangar/mcp-hangar-operator/issues/119)
* **api:** remove MCPServerGroup failover, sessionAffinity, and circuitBreaker ([#129](https://github.com/mcp-hangar/mcp-hangar-operator/issues/129)) ([854a09a](https://github.com/mcp-hangar/mcp-hangar-operator/commit/854a09a93baf6ae06aef62d31f28b818736c444a)), closes [#123](https://github.com/mcp-hangar/mcp-hangar-operator/issues/123)
* **api:** remove MCPServerGroup spec.strategy and status.activeStrategy ([#128](https://github.com/mcp-hangar/mcp-hangar-operator/issues/128)) ([a6a68bf](https://github.com/mcp-hangar/mcp-hangar-operator/commit/a6a68bfb816d114f57d6f1aff9c427303d84e2f9)), closes [#122](https://github.com/mcp-hangar/mcp-hangar-operator/issues/122)
* **controller:** reconcilers and the pod builder speak v1alpha2 ([#132](https://github.com/mcp-hangar/mcp-hangar-operator/issues/132)) ([741c4d3](https://github.com/mcp-hangar/mcp-hangar-operator/commit/741c4d3cdfc6128ef6d28c60c8217cc6e5153694))
