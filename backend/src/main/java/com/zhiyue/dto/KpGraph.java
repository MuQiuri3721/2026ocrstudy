package com.zhiyue.dto;

import java.util.List;

public record KpGraph(List<KpNode> nodes, List<Edge> edges) {

    public record Edge(String source, String target) {
    }
}
