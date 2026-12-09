package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.KpGraph;
import com.zhiyue.dto.KpNode;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Service
public class KnowledgeService {

    private final KnowledgePointMapper knowledgePointMapper;
    private final KpDependencyMapper dependencyMapper;

    public KnowledgeService(KnowledgePointMapper knowledgePointMapper,
                            KpDependencyMapper dependencyMapper) {
        this.knowledgePointMapper = knowledgePointMapper;
        this.dependencyMapper = dependencyMapper;
    }

    public KpNode detail(String code) {
        KnowledgePoint point = knowledgePointMapper.selectOne(new LambdaQueryWrapper<KnowledgePoint>()
                .eq(KnowledgePoint::getCode, code));
        if (point == null) {
            throw new BizException(404, "知识点不存在");
        }
        return toNode(point);
    }

    /** 沿 kp_dependency 向上 BFS，默认 3 层，返回节点与边供前端图谱渲染。 */
    public KpGraph prerequisites(String code, int depth) {
        if (detail(code) == null) {
            throw new BizException(404, "知识点不存在");
        }
        int maxDepth = Math.max(1, Math.min(depth, 5));

        Set<String> visited = new LinkedHashSet<>();
        visited.add(code);
        List<KpGraph.Edge> edges = new ArrayList<>();
        List<String> frontier = List.of(code);

        for (int level = 0; level < maxDepth; level++) {
            List<KpDependency> dependencies = dependencyMapper.selectList(
                    new LambdaQueryWrapper<KpDependency>().in(KpDependency::getTopicId, frontier));
            if (dependencies.isEmpty()) {
                break;
            }
            List<String> next = new ArrayList<>();
            for (KpDependency dependency : dependencies) {
                edges.add(new KpGraph.Edge(dependency.getPrerequisiteId(), dependency.getTopicId()));
                if (visited.add(dependency.getPrerequisiteId())) {
                    next.add(dependency.getPrerequisiteId());
                }
            }
            if (next.isEmpty()) {
                break;
            }
            frontier = next;
        }

        Map<String, KpNode> nodes = new LinkedHashMap<>();
        if (!visited.isEmpty()) {
            knowledgePointMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                            .in(KnowledgePoint::getCode, visited))
                    .forEach(point -> nodes.put(point.getCode(), toNode(point)));
        }
        return new KpGraph(new ArrayList<>(nodes.values()), edges);
    }

    private KpNode toNode(KnowledgePoint point) {
        return new KpNode(point.getCode(), point.getName(), point.getChapter(),
                point.getStage(), point.getExamWeight());
    }
}
