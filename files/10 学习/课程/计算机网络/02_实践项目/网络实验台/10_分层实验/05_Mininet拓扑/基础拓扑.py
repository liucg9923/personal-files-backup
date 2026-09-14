#!/usr/bin/env python3
from mininet.cli import CLI
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.net import Mininet
from mininet.topo import Topo


class BasicTopo(Topo):
    def build(self):
        h1 = self.addHost("h1")
        h2 = self.addHost("h2")
        h3 = self.addHost("h3")
        s1 = self.addSwitch("s1")
        s2 = self.addSwitch("s2")

        self.addLink(h1, s1, bw=10, delay="5ms")
        self.addLink(h3, s1, bw=10, delay="5ms")
        self.addLink(s1, s2, bw=5, delay="20ms")
        self.addLink(s2, h2, bw=10, delay="5ms")


def main():
    topo = BasicTopo()
    net = Mininet(topo=topo, link=TCLink, autoSetMacs=True)
    net.start()
    print("Try: pingall")
    print("Try: h1 ping -c 3 h2")
    print("Try: iperf h1 h2")
    CLI(net)
    net.stop()


if __name__ == "__main__":
    setLogLevel("info")
    main()

