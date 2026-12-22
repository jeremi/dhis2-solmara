-- List every saved object in a DHIS2 2.42 database that names a fixed place, level or period.
with layers as (select m.uid muid, m.name mname, w.* from map m join mapmapviews mm using(mapid) join mapview w using(mapviewid)),
r as (
select 'visualization' kind,v.uid,v.name,'place' ref,o.hierarchylevel lvl,o.uid||' '||o.name val from visualization v join visualization_organisationunits x using(visualizationid) join organisationunit o using(organisationunitid)
union all select 'visualization',v.uid,v.name,'level',x.orgunitlevel,'level '||x.orgunitlevel from visualization v join visualization_orgunitlevels x using(visualizationid)
union all select 'visualization',v.uid,v.name,'period',null,pt.name||' '||p.startdate from visualization v join visualization_periods x using(visualizationid) join period p using(periodid) join periodtype pt using(periodtypeid)
union all select 'visualization',v.uid,v.name,'place group',null,g.uid||' '||g.name from visualization v join visualization_itemorgunitgroups x using(visualizationid) join orgunitgroup g using(orgunitgroupid)
union all select 'map',w.muid,w.mname,'place',o.hierarchylevel,o.uid||' '||o.name from layers w join mapview_organisationunits x using(mapviewid) join organisationunit o using(organisationunitid)
union all select 'map',w.muid,w.mname,'level',x.orgunitlevel,'level '||x.orgunitlevel from layers w join mapview_orgunitlevels x using(mapviewid)
union all select 'map',w.muid,w.mname,'period',null,pt.name||' '||p.startdate from layers w join mapview_periods x using(mapviewid) join period p using(periodid) join periodtype pt using(periodtypeid)
union all select 'map',w.muid,w.mname,'date range',null,w.startdate::date||' to '||w.enddate::date from layers w where w.startdate is not null
union all select 'map',m.uid,m.name,'map centre',null,round(m.longitude::numeric,2)||','||round(m.latitude::numeric,2) from map m where m.longitude is not null
union all select 'eventVisualization',v.uid,v.name,'place',o.hierarchylevel,o.uid||' '||o.name from eventvisualization v join eventvisualization_organisationunits x using(eventvisualizationid) join organisationunit o using(organisationunitid)
union all select 'eventReport',v.uid,v.name,'place',o.hierarchylevel,o.uid||' '||o.name from eventreport v join eventreport_organisationunits x using(eventreportid) join organisationunit o using(organisationunitid)
union all select 'dataExchange',uid,name,'place and period',null,'see source.requests' from aggregatedataexchange
union all select 'indicator',uid,name,'place group',null,'OUG in formula' from indicator where numerator like '%OUG{%' or denominator like '%OUG{%'
union all select 'report',uid,name,'names the country or chiefdoms in text',null,'see design' from report where designcontent ~* 'sierra leone|chiefdom' or name ~* 'chiefdom'
)
select kind,uid,name,ref "reference",lvl "level",string_agg(distinct val,'; ' order by val) "values" from r group by 1,2,3,4,5 order by 1,3,2,4,5;
