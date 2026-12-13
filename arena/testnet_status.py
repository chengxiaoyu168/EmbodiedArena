"""Read a specified test subnet without loading keys, registering or setting weights."""
import argparse
import json
import time


def snapshot(graph, netuid):
    if int(graph.netuid) != netuid:
        raise ValueError("Unexpected subnet")
    nodes = []
    for uid, active, permit, incentive, dividends in zip(
        graph.uids, graph.active, graph.validator_permit,
        graph.incentive, graph.dividends, strict=True
    ):
        nodes.append(dict(uid=int(uid), active=bool(active),
                          validator_permit=bool(permit),
                          incentive=float(incentive), dividends=float(dividends)))
    return dict(network="test", netuid=netuid, block=int(graph.block),
                participants=len(nodes), validator_permits=sum(
                    n["validator_permit"] for n in nodes), nodes=nodes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netuid", required=True, type=int)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.netuid <= 65535:
        parser.error("Choose a non-root testnet netuid")
    from bittensor.core.metagraph import Metagraph
    graph = Metagraph(netuid=args.netuid, network="test", sync=True)
    while True:
        print(json.dumps(snapshot(graph, args.netuid), allow_nan=False), flush=True)
        if not args.watch:
            return
        time.sleep(60)
        graph.sync()


if __name__ == "__main__":
    main()
